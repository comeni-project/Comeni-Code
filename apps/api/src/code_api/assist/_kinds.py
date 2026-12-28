"""A proposal kind is a class (AI kinds spec, A1): the site it asks and the prompt it sends, its
rubric, and each step where kinds differ, from what an ask starts from to what an accepted
proposal binds its receipt to. Registered as defined; every other module asks `ProposalKind.of`."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Any, ClassVar, Literal
from urllib.parse import urlsplit

import yaml
from pydantic import TypeAdapter

from code_api.ai.services import RUBRICS, Rubric
from code_api.assist._edits import (
    add_candidate,
    candidate_edit,
    checked,
    figure_text,
    payload,
    reply_type,
    target_of,
)
from code_api.assist._refusals import BadSource, CopyChanged, InvalidEdit, WrongTarget
from code_api.assist._sites import NEW_FIGURE, text_digest, validate
from code_api.codec import as_json
from code_api.content import services as live
from code_figures import FigureKit
from code_schema import Node, Resource
from code_schema.edits import Edit
from code_schema.provenance import digest
from code_schema.refs import FigureRef, ItemRef, ResourceRef

if TYPE_CHECKING:
    from code_api.assist._asking import Ask
    from code_api.assist.models import DraftProposal
    from code_api.drafts.services import Draft, Revision

Context = dict[str, Any]
# The kinds' names, as the API's schemas take them; a test holds it to the classes.
KindName = Literal["block", "resource", "figure"]

# Told with an exam question a kit draws, whose answer is null and whose words hold its values.
VARIES = (
    "This question is drawn anew from a seed. In its stem and rationale, a name in double braces, "
    "as {{k}}, is a value its kit fills in, and {{answer}} is the answer, in the rationale only. "
    "Keep every name in double braces, change no other fact, and leave `variants` and the empty "
    "answer fields as they are."
)


class ProposalKind(ABC):
    KINDS: ClassVar[dict[str, ProposalKind]] = {}
    name: ClassVar[str]
    site: ClassVar[str]
    prompt: ClassVar[str]
    # Whether a proposal of it is replayed over a person's edits since its base (A1).
    replays: ClassVar[bool] = True
    # Whether it is applied by accepting it; a figure is applied by the composer's save.
    applied_here: ClassVar[bool] = True

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        ProposalKind.KINDS[cls.name] = cls()

    @staticmethod
    def of(proposal: DraftProposal | Ask) -> ProposalKind:
        return ProposalKind.KINDS[proposal.kind]

    @classmethod
    def by_prompt(cls, prompt_id: str) -> ProposalKind | None:
        return next((kind for kind in cls.KINDS.values() if kind.prompt == prompt_id), None)

    @property
    def rubric(self) -> Rubric:
        return RUBRICS[self.name]

    @abstractmethod
    def current(self, body: Ask, node: Node) -> dict[str, Any]:
        """What an ask starts from, once its target is checked."""

    def candidates(
        self, body: Ask, node: Node, draft: Draft, base: Revision
    ) -> list[dict[str, Any]]:
        """What the model may choose among; most kinds offer nothing."""
        return []

    def told(self, context: Context, node: Node, target: str, current: Context) -> None:
        """What its prompt is told beyond the context every kind shares; most add nothing."""
        return

    def edit(self, proposal: DraftProposal, node: Node, value: dict[str, Any]) -> Edit:
        return candidate_edit(node, proposal.target, value)

    def judged(
        self, proposal: DraftProposal, candidate: dict[str, Any]
    ) -> tuple[dict[str, Any], list[dict[str, str]]] | None:
        """What the judge scores and the public sources it adds; None when the candidate is not
        among the proposal's own."""
        return candidate, []

    @abstractmethod
    def scored(self, proposal: DraftProposal, node: Node, value: Context) -> Context:
        """A reply's value checked, and what of it is judged."""

    def bound(self, node: Node, target: str) -> ItemRef:
        """The item an accepted proposal's receipt is bound to."""
        return target_of(target)

    def matches(
        self, proposal: DraftProposal, value: dict[str, Any], score_value: dict[str, Any]
    ) -> bool:
        """Whether the value accepted is the one the judge scored."""
        return digest(value) == digest(score_value)

    def receipt_sources(self, proposal: DraftProposal) -> list[dict[str, Any]]:
        """Sources its receipt names beyond the request's own."""
        return []


class BlockKind(ProposalKind):
    """A block, a question, an exam question or the problem's text, drafted in place."""

    name, site, prompt = "block", "page-drafting", "draft-block@1"

    def current(self, body: Ask, node: Node) -> dict[str, Any]:
        if isinstance(target_of(body.target), FigureRef):
            raise WrongTarget("Use the figure composer's Ask.")
        return payload(node, body.target)

    def told(self, context: Context, node: Node, target: str, current: Context) -> None:
        schema = reply_type(node, target)
        if current.get("answer", {}).get("kind") == "varied":
            context["varies"] = VARIES
        context["item_schema"] = (
            {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}
            if target == "problem"
            else TypeAdapter(schema).json_schema()
        )

    def scored(self, proposal: DraftProposal, node: Node, value: Context) -> Context:
        candidate = self.edit(proposal, node, value).run(node)
        validate(proposal.draft, proposal.base_revision, candidate)
        return payload(candidate, proposal.target)


class ResourceKind(ProposalKind):
    """An outside resource, chosen among candidates (the node's or the index's)."""

    name, site, prompt = "resource", "resource-suggestion", "suggest-resource@1"
    replays = False

    def candidates(
        self, body: Ask, node: Node, draft: Draft, base: Revision
    ) -> list[dict[str, Any]]:
        given = list(body.candidates)
        if not given:
            taken = {r.url for r in node.resources}
            offered = {
                resource.url: (indexed.id, at, resource)
                for indexed in live.current().nodes.values()
                for at, resource in enumerate(indexed.resources)
                if resource.url not in taken
            }
            given = [
                {"id": f"indexed-{node_id}-{at}", **as_json(resource)}
                for node_id, at, resource in list(offered.values())[:30]
            ]
        captured = []
        for at, entry in enumerate(given):
            identity = str(entry.get("id", f"candidate-{at}"))
            resource = as_json(checked(Resource, {k: v for k, v in entry.items() if k != "id"}))
            url = urlsplit(resource["url"])
            if (
                url.scheme not in {"http", "https"}
                or not url.hostname
                or url.username
                or url.password
            ):
                raise BadSource("A candidate needs an HTTP(S) URL without credentials.")
            validate(draft, base, add_candidate(node, resource).run(node))
            captured.append({"id": identity, **resource})
        if not captured or len({c["id"] for c in captured}) != len(captured):
            raise BadSource("Supply distinct resource candidates, or index resources first.")
        return captured

    def current(self, body: Ask, node: Node) -> dict[str, Any]:
        if body.target != "resources":
            raise WrongTarget("Resource suggestions belong to Resources.")
        return {}

    @staticmethod
    def _chosen(proposal: DraftProposal, identity: object) -> dict[str, Any] | None:
        found = next((item for item in proposal.candidates if item["id"] == identity), None)
        return None if found is None else {key: v for key, v in found.items() if key != "id"}

    def edit(self, proposal: DraftProposal, node: Node, value: dict[str, Any]) -> Edit:
        if set(value) != {"candidate_id"}:
            raise BadSource("Select a declared candidate id.")
        chosen = self._chosen(proposal, value["candidate_id"])
        if chosen is None:
            raise BadSource("The resource was not among this request's candidates.")
        return add_candidate(node, chosen)

    def judged(
        self, proposal: DraftProposal, candidate: dict[str, Any]
    ) -> tuple[dict[str, Any], list[dict[str, str]]] | None:
        if not candidate.get("candidate_id"):
            return candidate, []
        chosen = self._chosen(proposal, candidate["candidate_id"])
        if chosen is None:
            return None
        return chosen, [
            {key: chosen[key] for key in ("title", "url", "licence") if chosen.get(key)}
        ]

    def scored(self, proposal: DraftProposal, node: Node, value: Context) -> Context:
        validate(proposal.draft, proposal.base_revision, self.edit(proposal, node, value).run(node))
        return self._chosen(proposal, value["candidate_id"]) or {}

    def bound(self, node: Node, target: str) -> ItemRef:
        # A resource is added at the list's end: its receipt goes to the place it takes.
        return ResourceRef(len(node.resources))

    def matches(
        self, proposal: DraftProposal, value: dict[str, Any], score_value: dict[str, Any]
    ) -> bool:
        chosen = self._chosen(proposal, value.get("candidate_id"))
        return chosen is not None and digest(chosen) == digest(score_value)

    def receipt_sources(self, proposal: DraftProposal) -> list[dict[str, Any]]:
        if proposal.raw is None:
            return []
        selected = proposal.raw["value"].get("candidate_id")
        return [{"hash": digest(c)} for c in proposal.candidates if c["id"] == selected]


class FigureKind(ProposalKind):
    """A figure's data, asked from the composer's working copy and saved by the composer."""

    name, site, prompt = "figure", "figure-data", "draft-figure@1"
    applied_here = False

    def current(self, body: Ask, node: Node) -> dict[str, Any]:
        if not isinstance(target_of(body.target), FigureRef):
            raise WrongTarget("Choose a figure target.")
        if body.target != NEW_FIGURE:
            payload(node, body.target)
        if body.copy_text is None or body.copy_digest != text_digest(body.copy_text):
            raise CopyChanged("The figure working copy changed before asking.")
        try:
            current = yaml.safe_load(body.copy_text)
        except yaml.YAMLError:
            raise InvalidEdit("The figure working copy is not valid YAML.") from None
        if not isinstance(current, dict) or "component" not in current:
            raise WrongTarget("Choose a figure component first.")
        return current

    def told(self, context: Context, node: Node, target: str, current: Context) -> None:
        component = FigureKit.KITS.get(current.get("component", ""))
        if component is None:
            raise WrongTarget("Choose a known figure component first.")
        context["component_schema"] = component.schema
        context["example"] = component.starter

    def scored(self, proposal: DraftProposal, node: Node, value: Context) -> Context:
        figure_text(value, proposal.context["current"]["component"])
        source = value.get("source")
        if (
            source
            and source != proposal.context["current"].get("source")
            and source.get("url") not in {s["url"] for s in proposal.sources if s.get("public")}
        ):
            raise BadSource("The figure cited an unseen source.")
        if proposal.target == NEW_FIGURE:
            return value
        return payload(self.edit(proposal, node, value).run(node), proposal.target)
