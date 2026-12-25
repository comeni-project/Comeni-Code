"""Model help's routes (M5): a draft's proposals and their receipts, and the assistant's
sessions (S15). Each proposed edit is an ordinary draft proposal."""

from typing import Literal, cast
from uuid import UUID

from django.http import HttpRequest
from ninja import Router, Schema

from code_api.accounts.access import member, studio
from code_api.accounts.services import Role
from code_api.assist import services as ai_drafting
from code_api.assist.schemas import (
    AcceptProposalIn,
    AssistantActionOut,
    AssistantSessionCreateIn,
    AssistantSessionListOut,
    AssistantSessionOut,
    AssistantTurnIn,
    AssistantTurnOut,
    CreateProposalIn,
    ProposalOut,
)
from code_api.assist.services import (
    Ask,
    AssistantSession,
    AssistantTurn,
    DraftProposal,
    NoSuchProposal,
    Passage,
)
from code_api.drafts import services as drafts
from code_api.drafts.schemas import DraftOut
from code_api.errors import Message, ProblemOut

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
    return shown(ai_drafting.ask(drafts.get(draft_id), _asked(body), by=member(request)))


def _asked(body: CreateProposalIn) -> Ask:
    """What the request asks for, as the domain reads it."""
    return Ask(
        request_id=body.request_id,
        based_on=body.based_on,
        kind=body.kind,
        target=body.target,
        instruction=body.instruction,
        sources=tuple(Passage(**source.model_dump()) for source in body.sources),
        candidates=tuple(body.candidates),
        figure_at=body.figure_at,
        figure_question=body.figure_question,
        copy_text=body.copy_text,
        copy_digest=body.copy_digest,
    )


@router.get("/{draft_id}/ai/proposals/{identity}", response={200: ProposalOut, 404: Message})
def read_proposal(request: HttpRequest, draft_id: UUID, identity: UUID) -> ProposalOut:
    return shown(_find(draft_id, identity))


@router.post(
    "/{draft_id}/ai/proposals/{identity}/accept", response={200: AppliedProposalOut, **ERRORS}
)
def accept_proposal(
    request: HttpRequest, draft_id: UUID, identity: UUID, body: AcceptProposalIn
) -> AppliedProposalOut:

    proposal = _find(draft_id, identity)
    ai_drafting.accept(
        proposal, by=member(request), based_on=body.based_on, resolutions=body.resolutions
    )
    proposal.refresh_from_db()
    _, findings = drafts.node_of(proposal.draft)
    return AppliedProposalOut(
        draft=DraftOut.of(proposal.draft),
        proposal=shown(proposal),
        warnings=[ProblemOut.of(p) for p in findings],
    )


@router.post("/{draft_id}/ai/proposals/{identity}/discard", response={200: ProposalOut, **ERRORS})
def discard_proposal(request: HttpRequest, draft_id: UUID, identity: UUID) -> ProposalOut:
    proposal = _find(draft_id, identity)
    ai_drafting.discard(proposal)
    proposal.refresh_from_db()
    return shown(proposal)


# ── The assistant (S15) ──

assistant = Router(tags=["studio"], auth=studio(Role.AUTHOR))


def _turn_out(turn: AssistantTurn) -> AssistantTurnOut:
    return AssistantTurnOut(
        number=turn.number,
        request_id=turn.request_id,
        user_text=turn.user_text,
        answer=turn.answer,
        state=turn.state,  # type: ignore[arg-type]
        code=turn.code,
        created_at=turn.created_at,
        actions=[
            AssistantActionOut(
                number=action.number,
                target=action.target,
                instruction=action.instruction,
                proposal_id=None if action.proposal is None else action.proposal.public_id,
                proposal_state=(
                    action.proposal.state
                    if action.proposal is not None
                    else "failed"
                    if action.code
                    else None
                ),
                code=action.code,
                detail=action.detail,
            )
            for action in turn.actions.all()
        ],
    )


def session_out(session: AssistantSession) -> AssistantSessionOut:
    """A conversation as the page shows it: its turns and their actions, fetched once."""
    return AssistantSessionOut(
        public_id=session.public_id,
        draft_id=session.draft.public_id,
        node_id=session.draft.node_id,
        revision=drafts.latest(session.draft).number,
        created_at=session.created_at,
        turns=[
            _turn_out(turn)
            for turn in session.turns.select_related("job").prefetch_related(
                "actions__proposal__job"
            )
        ],
    )


@assistant.get("/sessions", response=list[AssistantSessionListOut])
def sessions(request: HttpRequest) -> list[AssistantSessionListOut]:
    return [
        AssistantSessionListOut(
            public_id=listed.session.public_id,
            draft_id=listed.session.draft.public_id,
            node_id=listed.session.draft.node_id,
            created_at=listed.session.created_at,
            updated_at=listed.session.updated_at,
            turn_count=listed.turns,
        )
        for listed in ai_drafting.list_sessions(by=member(request))
    ]


@assistant.post("/sessions", response={200: AssistantSessionOut, **ERRORS})
def create_session(request: HttpRequest, body: AssistantSessionCreateIn) -> AssistantSessionOut:
    draft = drafts.get(body.draft_id)
    return session_out(ai_drafting.create_session(draft, by=member(request)))


@assistant.get("/sessions/{identity}", response={200: AssistantSessionOut, 404: Message})
def read_session(request: HttpRequest, identity: UUID) -> AssistantSessionOut:
    return session_out(ai_drafting.session_of(identity, by=member(request)))


@assistant.post("/sessions/{identity}/turns", response={200: AssistantSessionOut, **ERRORS})
def send_turn(request: HttpRequest, identity: UUID, body: AssistantTurnIn) -> AssistantSessionOut:
    by = member(request)
    session = ai_drafting.session_of(identity, by=by)
    return session_out(ai_drafting.send_turn(session, body.request_id, body.text, by=by))
