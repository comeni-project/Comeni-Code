"""Author-visible proposal and receipt routes, scoped to one Studio draft."""

from typing import Literal, cast
from uuid import UUID

from django.http import HttpRequest
from ninja import Router, Schema

from code_api.accounts.access import member, studio
from code_api.accounts.roles import Role
from code_api.drafts import services as drafts
from code_api.errors import Message, ProblemOut
from code_api.studio import ai_drafting
from code_api.studio.ai_refusals import NoSuchProposal
from code_api.studio.ai_schemas import (
    AcceptProposalIn,
    CreateProposalIn,
    ProposalOut,
)
from code_api.studio.models import DraftProposal
from code_api.studio.schemas import DraftOut

router = Router(tags=["studio"], auth=studio(Role.AUTHOR))
ERRORS = {403: Message, 404: Message, 409: Message, 422: Message}


class AppliedProposalOut(Schema):
    draft: DraftOut
    proposal: ProposalOut
    warnings: list[ProblemOut]


def shown(proposal: DraftProposal) -> ProposalOut:
    call = proposal.call
    receipt = (
        None
        if call is None
        else {
            "call_id": call.pk,
            "requested_by": None
            if proposal.requested_by is None
            else str(proposal.requested_by.public_id),
            "applied_by": None
            if proposal.applied_by is None
            else str(proposal.applied_by.public_id),
            "accepted_revision": None
            if proposal.accepted_revision is None
            else proposal.accepted_revision.number,
            "model": call.model,
            "connection": call.connection_name,
            "prompt_id": call.prompt_id,
            "settings": call.call_settings,
            "tokens_in": call.tokens_in,
            "tokens_out": call.tokens_out,
            "cost": None if call.cost is None else str(call.cost),
            "duration_ms": call.duration_ms,
            "outcome": call.outcome,
        }
    )
    return ProposalOut(
        public_id=proposal.public_id,
        kind=cast(Literal["block", "resource", "figure"], proposal.kind),
        target=proposal.target,
        base_revision=proposal.base_revision.number,
        state=cast(
            Literal["queued", "running", "ready", "refused", "failed", "accepted", "discarded"],
            proposal.state,
        ),
        instruction=proposal.instruction,
        current=proposal.context.get("current", {}),
        raw=proposal.raw,
        candidate=proposal.candidate,
        sources=proposal.sources,
        candidates=proposal.candidates,
        conflicts=proposal.conflicts,
        findings=proposal.findings,
        code=proposal.code,
        detail=proposal.detail,
        receipt=receipt,
        copy_digest=proposal.copy_digest,
        accepted_revision=None
        if proposal.accepted_revision is None
        else proposal.accepted_revision.number,
        created_at=proposal.created_at,
        evaluations=proposal.evaluations,
    )


def _find(draft_id: UUID, identity: UUID) -> DraftProposal:
    found = (
        DraftProposal.objects.select_related("base_revision", "accepted_revision", "call", "job")
        .filter(draft__public_id=draft_id, public_id=identity)
        .first()
    )
    if found is None:
        raise NoSuchProposal()
    return found


@router.get("/{draft_id}/ai/proposals", response={200: list[ProposalOut], 404: Message})
def list_proposals(request: HttpRequest, draft_id: UUID, target: str = "") -> list[ProposalOut]:
    proposals = DraftProposal.objects.filter(draft=drafts.get(draft_id)).select_related(
        "base_revision", "accepted_revision", "call", "job"
    )
    if target:
        proposals = proposals.filter(target=target)
    return [shown(p) for p in proposals.order_by("-created_at", "-pk")[:30]]


@router.post("/{draft_id}/ai/proposals", response={200: ProposalOut, **ERRORS})
def create_proposal(request: HttpRequest, draft_id: UUID, body: CreateProposalIn) -> ProposalOut:
    return shown(ai_drafting.create(drafts.get(draft_id), body, by=member(request)))


@router.get("/{draft_id}/ai/proposals/{identity}", response={200: ProposalOut, 404: Message})
def read_proposal(request: HttpRequest, draft_id: UUID, identity: UUID) -> ProposalOut:
    return shown(_find(draft_id, identity))


@router.post(
    "/{draft_id}/ai/proposals/{identity}/accept", response={200: AppliedProposalOut, **ERRORS}
)
def accept_proposal(
    request: HttpRequest, draft_id: UUID, identity: UUID, body: AcceptProposalIn
) -> AppliedProposalOut:
    from code_api.studio.api import draft_out

    proposal = _find(draft_id, identity)
    ai_drafting.accept(
        proposal, by=member(request), based_on=body.based_on, resolutions=body.resolutions
    )
    proposal.refresh_from_db()
    _, findings = drafts.node_of(proposal.draft)
    return AppliedProposalOut(
        draft=draft_out(proposal.draft),
        proposal=shown(proposal),
        warnings=[ProblemOut.of(p) for p in findings],
    )


@router.post("/{draft_id}/ai/proposals/{identity}/discard", response={200: ProposalOut, **ERRORS})
def discard_proposal(request: HttpRequest, draft_id: UUID, identity: UUID) -> ProposalOut:
    proposal = _find(draft_id, identity)
    ai_drafting.discard(proposal)
    proposal.refresh_from_db()
    return shown(proposal)
