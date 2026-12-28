"""Asking for a proposal: what was asked checked against the draft, then a job queued."""

from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from django.db import transaction

from code_api.accounts.services import Role, User, active
from code_api.ai.services import Refused
from code_api.ai.services import resolve as route_for
from code_api.assist import _running
from code_api.assist._context import build_messages
from code_api.assist._kinds import ProposalKind
from code_api.assist._refusals import (
    BadSource,
    ModelRefused,
    ProposalClosed,
)
from code_api.assist.models import DraftProposal
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft
from code_api.jobs import services as lifecycle
from code_schema.provenance import digest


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
    kind: str  # a ProposalKind's name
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
    kind = ProposalKind.of(body)
    route = route_for(kind.site)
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
        candidates = kind.candidates(body, node, locked, base)
        current = kind.current(body, node)
        prompt_id = kind.prompt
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
        lifecycle.send(proposal.job, lambda: _running.enqueue(str(proposal.public_id)))
    return proposal
