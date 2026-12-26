"""A draft as it stands, read once for a whole request: its latest revision, its node, the keys a
reviewer judges and the judge's current scores. Each part is worked out when first asked for and
kept, so a caller passes this on instead of reading the draft again."""

from dataclasses import dataclass
from functools import cached_property
from typing import Any

from code_api.assist import services as assist
from code_api.assist.services import DraftScore
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft, Revision
from code_api.review._keys import Key, review_keys
from code_schema import FigureBlock, Node
from code_schema.problems import Problem
from code_schema.refs import FigureRef


def _target(key: Key) -> str:
    """What a score names: a figure block is judged by its file."""
    return str(FigureRef(key.content.file)) if isinstance(key.content, FigureBlock) else key.key


@dataclass(frozen=True)
class Reading:
    """A draft's `Look` with what review adds: the keys a reviewer judges and the judge's scores
    (composition, not a subclass: drafts knows nothing of review). `scored` is the draft's scores
    when a list asked assist for many drafts at once."""

    look: drafts.Look
    scored: list[DraftScore] | None = None

    @classmethod
    def of(cls, draft: Draft) -> Reading:
        return cls(drafts.Look(draft))

    @property
    def draft(self) -> Draft:
        return self.look.draft

    @property
    def revision(self) -> Revision:
        return self.look.revision

    @property
    def _read(self) -> tuple[Node | None, list[Problem]]:
        return self.look.read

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
        held = (
            self.scored if self.scored is not None else assist.scores([self.draft])[self.draft.pk]
        )
        for made in sorted(held, key=lambda score: (score.revision.number, score.pk)):
            if made.revision.number <= self.revision.number:
                latest[made.target] = made
        found = {}
        for key in self.keys:
            score = latest.get(_target(key))
            if score is not None and assist.still_judged(score, self.node):
                found[key.key] = {
                    "overall": score.overall,
                    "version": score.rubric_version,
                    "parts": score.parts,
                    "model": score.judge_model,
                }
        return found
