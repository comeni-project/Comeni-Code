"""A draft as it stands, read once for a whole request: its latest revision, its node, the keys a
reviewer judges and the judge's current scores. Each part is worked out when first asked for and
kept, so a caller passes this on instead of reading the draft again."""

from dataclasses import dataclass
from functools import cached_property
from typing import Any

from code_api.drafts import services as drafts
from code_api.drafts.services import Draft, Revision
from code_api.studio.ai_refusals import DraftingError
from code_api.studio.keys import Key, review_keys
from code_api.studio.models import DraftScore
from code_schema import FigureBlock, Node
from code_schema.problems import Problem
from code_schema.provenance import digest
from code_schema.refs import FigureRef


def _target(key: Key) -> str:
    """What a score names: a figure block is judged by its file."""
    return str(FigureRef(key.content.file)) if isinstance(key.content, FigureBlock) else key.key


@dataclass(frozen=True)
class Reading:
    draft: Draft

    @cached_property
    def revision(self) -> Revision:
        return drafts.latest(self.draft)

    @cached_property
    def _read(self) -> tuple[Node | None, list[Problem]]:
        return drafts.node_of(self.draft, self.revision)

    @property
    def node(self) -> Node | None:
        """None when the files no longer read against the index."""
        return self._read[0]

    @property
    def problems(self) -> list[Problem]:
        return self._read[1]

    @cached_property
    def keys(self) -> list[Key]:
        """The review keys, in reading order (M4.9a spec, M4V.1); none when it does not read."""
        return [] if self.node is None else review_keys(self.node, self.revision.images)

    @cached_property
    def scores(self) -> dict[str, dict[str, Any]]:
        """The judge's latest score by key, for the keys whose content is still what was judged."""
        if self.node is None:
            return {}
        latest: dict[str, DraftScore] = {}
        for made in DraftScore.objects.filter(
            draft=self.draft, revision__number__lte=self.revision.number
        ).order_by("revision__number", "pk"):
            latest[made.target] = made
        found = {}
        for key in self.keys:
            score = latest.get(_target(key))
            if score is not None and self._judged(score, self.node):
                found[key.key] = {
                    "overall": score.overall,
                    "version": score.rubric_version,
                    "parts": score.parts,
                    "model": score.judge_model,
                }
        return found

    @staticmethod
    def _judged(score: DraftScore, node: Node) -> bool:
        from code_api.studio.ai_edits import payload

        try:
            return score.content_digest == digest(payload(node, score.target))
        except DraftingError:
            return False
