"""The review API (M4.5 spec, M4R.6): submit, withdraw, approve, send back, the review, and the
queue. Who may take a step is `review.services`' to say; too low a role is CA0102. The draft steps
are mounted at /studio/drafts beside the drafts API, the queue at /studio/review."""

from typing import Any, Literal
from uuid import UUID

from django.http import HttpRequest
from ninja import Router, Schema

from code_api.accounts.access import member, studio
from code_api.accounts.schemas import MemberOut
from code_api.accounts.services import Role
from code_api.drafts import services as drafts
from code_api.drafts.schemas import DraftOut
from code_api.errors import Message
from code_api.review import services as review
from code_api.review.schemas import (
    QueuedDraftOut,
    QueueKeyOut,
    ReviewOut,
    ReviewQuestionOut,
    review_out,
    review_question_out,
)
from code_api.review.services import label

router = Router(tags=["studio"], auth=studio(Role.AUTHOR))


# ── Review (M4.5 spec, M4R.6) ────────────────────────────────────────────────────────────────────


class SubmitIn(Schema):
    revision: int


class ApproveIn(Schema):
    revision: int
    reason: str = ""  # required only when an operator approves their own draft


class SendBackIn(Schema):
    revision: int | None = None  # names the submitted revision when sending back from review
    reason: str = ""


class GivenIn(Schema):
    """An option's index for a choice, a number for a number. Taken as any JSON value, so that
    `true` or "1" reach the grader and are refused as CA0218, not coerced."""

    given: Any


_ACT_RESPONSES = {200: DraftOut, 403: Message, 404: Message, 409: Message, 422: Message}


@router.post("/{public_id}/submit", response=_ACT_RESPONSES, summary="Submit for review")
def submit(request: HttpRequest, public_id: UUID, body: SubmitIn) -> DraftOut:
    draft = drafts.get(public_id)
    return DraftOut.of(review.submit(draft, revision=body.revision, by=member(request)))


@router.post("/{public_id}/withdraw", response=_ACT_RESPONSES, summary="Withdraw from review")
def withdraw(request: HttpRequest, public_id: UUID) -> DraftOut:
    return DraftOut.of(review.withdraw(drafts.get(public_id), by=member(request)))


@router.post("/{public_id}/approve", response=_ACT_RESPONSES, summary="Approve")
def approve(request: HttpRequest, public_id: UUID, body: ApproveIn) -> DraftOut:
    draft, by = drafts.get(public_id), member(request)
    return DraftOut.of(review.approve(draft, revision=body.revision, reason=body.reason, by=by))


@router.post("/{public_id}/send-back", response=_ACT_RESPONSES, summary="Send back to its author")
def send_back(request: HttpRequest, public_id: UUID, body: SendBackIn) -> DraftOut:
    draft, by = drafts.get(public_id), member(request)
    return DraftOut.of(review.send_back(draft, reason=body.reason, by=by, revision=body.revision))


_REVIEW_RESPONSES = {200: ReviewOut, 403: Message, 404: Message, 409: Message, 422: Message}


@router.get(
    "/{public_id}/review",
    response=_REVIEW_RESPONSES,
    summary="Your review of the submitted revision",
)
def your_review(request: HttpRequest, public_id: UUID) -> ReviewOut:
    return review_out(review.review_of(drafts.get(public_id), by=member(request)))


class VerdictIn(Schema):
    key: str
    verdict: Literal["approved", "changes"] | None  # null clears it
    note: str = ""
    score_agreement: bool | None = None


class VerdictsIn(Schema):
    revision: int
    verdicts: list[VerdictIn]


@router.put(
    "/{public_id}/review/verdicts",
    response=_REVIEW_RESPONSES,
    summary="Set verdicts, all or nothing",
)
def set_verdicts(request: HttpRequest, public_id: UUID, body: VerdictsIn) -> ReviewOut:
    given = [review.Given(v.key, v.verdict, v.note, v.score_agreement) for v in body.verdicts]
    draft, by = drafts.get(public_id), member(request)
    return review_out(review.set_verdicts(draft, revision=body.revision, verdicts=given, by=by))


@router.put(
    "/{public_id}/review/answers/{question_id}",
    response={200: ReviewQuestionOut, 403: Message, 404: Message, 409: Message, 422: Message},
    summary="Answer one question",
)
def answer(
    request: HttpRequest, public_id: UUID, question_id: str, body: GivenIn
) -> ReviewQuestionOut:
    draft = drafts.get(public_id)
    return review_question_out(review.answer(draft, question_id, body.given, by=member(request)))


queue_router = Router(tags=["studio"], auth=studio(Role.REVIEWER))


@queue_router.get("", response=list[QueuedDraftOut], summary="The drafts to review, and their keys")
def queue(request: HttpRequest) -> list[QueuedDraftOut]:
    return [
        QueuedDraftOut(
            public_id=queued.draft.public_id,
            node_id=queued.draft.node_id,
            title=queued.title,
            revision=queued.revision,
            submitted_at=queued.submitted_at,
            contributors=[MemberOut.of(user) for user in queued.contributors],
            reads=queued.reads,
            keys=[
                QueueKeyOut(
                    key=k.key.key,
                    kind=k.key.kind,
                    label=label(k.key),
                    verdict=k.verdict,
                    answered=k.answered,
                    score=None if k.score is None else int(k.score["overall"]),
                    score_agreement=k.score_agreement,
                )
                for k in queued.keys
            ],
        )
        for queued in review.queue(member(request))
    ]
