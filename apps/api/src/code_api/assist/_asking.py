"""Asking for a proposal: what was asked checked against the draft, then a job queued."""

from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

import yaml
from django.db import transaction

from code_api.accounts.access import active
from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.ai.resolve import Refused
from code_api.ai.resolve import resolve as route_for
from code_api.assist._context import build_messages
from code_api.assist._edits import (
    add_candidate,
    checked,
    payload,
    target_of,
)
from code_api.assist._refusals import (
    BadSource,
    CopyChanged,
    InvalidEdit,
    ModelRefused,
    ProposalClosed,
    WrongTarget,
)
from code_api.assist._running import _send
from code_api.assist._sites import NEW_FIGURE, PROMPTS, SITES, text_digest, validate
from code_api.assist.models import DraftProposal
from code_api.codec import as_json
from code_api.content import live
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft, Revision
from code_api.jobs import lifecycle
from code_schema import Node, Resource
from code_schema.provenance import digest
from code_schema.refs import FigureRef


@dataclass(frozen=True)
class Passage:
    """A passage a person gives the model, with its licence (M5)."""

    id: str
    title: str
    licence: str
    excerpt: str
    url: str = ""
    public: bool = False


@dataclass(frozen=True)
class Ask:
    """What a person asks a model for, about one target of a draft at one revision. The route
    reads it from a request; the assistant makes one for each action it proposes."""

    request_id: UUID
    based_on: int
    kind: str  # block, resource or figure
    target: str
    instruction: str
    sources: tuple[Passage, ...] = ()
    candidates: tuple[dict[str, Any], ...] = ()
    figure_at: int | None = None
    figure_question: str | None = None
    copy_text: str | None = None
    copy_digest: str = ""

    def as_json(self) -> dict[str, Any]:
        """As JSON, for the digest that recognises the same request asked again."""
        held = asdict(self)
        held["request_id"] = str(self.request_id)
        held["sources"] = [asdict(source) for source in self.sources]
        held["candidates"] = list(self.candidates)
        return held


def _sources(body: Ask) -> list[dict[str, Any]]:
    sources = [asdict(source) for source in body.sources]
    if len({s["id"] for s in sources}) != len(sources):
        raise BadSource("Each source needs its own id.")
    for source in sources:
        url = urlsplit(source["url"])
        if source["url"] and (
            url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password
        ):
            raise BadSource("A source link must be an HTTP(S) URL without credentials.")
        if any(
            (url.hostname or "") == domain or (url.hostname or "").endswith("." + domain)
            for domain in ("khanacademy.org", "khanacademy.com")
        ):
            raise BadSource("Khan Academy can be linked, but its material is not sent to a model.")
    return sources


def _candidates(body: Ask, node: Node, draft: Draft, base: Revision) -> list[dict[str, Any]]:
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
        if url.scheme not in {"http", "https"} or not url.hostname or url.username or url.password:
            raise BadSource("A candidate needs an HTTP(S) URL without credentials.")
        validate(draft, base, add_candidate(node, resource).run(node))
        captured.append({"id": identity, **resource})
    if not captured or len({c["id"] for c in captured}) != len(captured):
        raise BadSource("Supply distinct resource candidates, or index resources first.")
    return captured


def ask(draft: Draft, body: Ask, *, by: User) -> DraftProposal:
    active(by, Role.AUTHOR, "use AI drafting")
    existing = DraftProposal.objects.filter(draft=draft, request_id=body.request_id).first()
    if existing is not None:
        if (
            existing.requested_by_id != by.pk
            or existing.kind != body.kind
            or existing.target != body.target
            or existing.context.get("request_hash") != digest(body.as_json())
        ):
            raise ProposalClosed("This request id already names a different proposal.")
        return existing
    route = route_for(SITES[body.kind])
    if isinstance(route, Refused):
        raise ModelRefused(route.code, route.sentence)
    with transaction.atomic():
        locked = drafts.lock(draft)
        drafts.need(locked, Draft.State.OPEN)
        duplicate = DraftProposal.objects.filter(draft=locked, request_id=body.request_id).first()
        if duplicate is not None:
            return ask(locked, body, by=by)
        base = drafts.latest(locked)
        if base.number != body.based_on:
            raise drafts.Stale(base)
        node = drafts.readable(locked, base)
        sources = _sources(body)
        candidates = _candidates(body, node, locked, base) if body.kind == "resource" else []
        if body.kind == "resource":
            if body.target != "resources":
                raise WrongTarget("Resource suggestions belong to Resources.")
            current: dict[str, Any] = {}
        elif body.kind == "figure":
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
        else:
            if isinstance(target_of(body.target), FigureRef):
                raise WrongTarget("Use the figure composer's Ask.")
            current = payload(node, body.target)
        prompt_id = PROMPTS[body.kind]
        messages = build_messages(
            prompt_id, node, body.target, body.instruction, sources, candidates, current
        )
        proposal = DraftProposal.objects.create(
            job=lifecycle.start("ai-drafting", by=by),
            draft=locked,
            base_revision=base,
            requested_by=by,
            request_id=body.request_id,
            kind=body.kind,
            target=body.target,
            instruction=body.instruction,
            prompt_id=prompt_id,
            sources=sources,
            candidates=candidates,
            copy_digest=body.copy_digest,
            context={
                "current": current,
                "messages": messages,
                "request_hash": digest(body.as_json()),
                "figure_at": body.figure_at,
                "figure_question": body.figure_question,
            },
        )
        transaction.on_commit(lambda: _send(str(proposal.public_id)))
    return proposal
