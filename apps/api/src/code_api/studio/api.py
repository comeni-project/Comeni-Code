"""The Studio drafts API (M4.4 spec, M4W.4): open, read, list, discard, and the content API's edits;
and review (M4.5 spec, M4R.6): submit, withdraw, reject, approve, send back, the review and the log.

Every route is the team's: `studio(Role.AUTHOR)`, so any author or above (M4W.1). Who may take a
review step past that is `studio.review`'s to say; too low a role is CA0102, as M4.3's gate says.
"""

from dataclasses import fields as dataclass_fields
from dataclasses import replace
from typing import Annotated, Any, Literal
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import File, Form, Router, Schema, Status
from ninja.files import UploadedFile
from pydantic import BeforeValidator, Field

from code_api.accounts.access import member, studio
from code_api.accounts.api import MemberOut
from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.content import live
from code_api.content.problems import seed_of
from code_api.content.reads import pool_out
from code_api.content.schemas import ExamPoolOut
from code_api.drafts import _commons as commons
from code_api.drafts import services as drafts
from code_api.drafts.services import LIVE_STATES, Draft, DraftState, history
from code_api.errors import DomainError, Message, ProblemOut, Unreadable
from code_api.studio import landing, review
from code_api.studio.ai_schemas import FigureAssociationIn
from code_api.studio.schemas import (
    ChecklistOut,
    DraftOut,
    DraftSummaryOut,
    EventOut,
    FilesOut,
    NodeProblemOut,
    QuestionChecksOut,
    ReviewOut,
    ReviewQuestionOut,
    RevisionOut,
    StudioFigureOut,
    VerifyOut,
    figure_out,
    node_out,
    problem_out,
    requests_out,
    review_out,
    review_question_out,
)
from code_schema import ImageRecord, Level
from code_schema.edits import (
    AddFigure,
    AddImage,
    AnyEdit,
    Edit,
    SetFigure,
    SetImageRecord,
    SetProblem,
)
from code_schema.figures import drawable
from code_schema.images import MAX_IMAGE_BYTES, free_name, sniff
from code_schema.variants import draw

router = Router(tags=["studio"], auth=studio(Role.AUTHOR))


class NoSuchRevision(DomainError):
    code, status = "CA0209", 404
    says = "No revision has this number."


class NoSuchImage(DomainError):
    code, status = "CA0225", 404

    def __init__(self, file: str) -> None:
        super().__init__(f"This draft has no image {file}.")


class ProposalElsewhere(DomainError):
    code, status = "CA0228", 422
    says = "An AI figure proposal is kept with an add-figure or a set-figure edit."


class ImageElsewhere(DomainError):
    code, status = "CA0229", 422
    says = "An uploaded image comes with an add-image or a set-image-record edit."


class NoSuchExamQuestion(DomainError):
    code, status = "CA0201", 404

    def __init__(self, question_id: str) -> None:
        super().__init__(f"This draft has no exam question {question_id}.")


class NewNodeIn(Schema):
    title: str
    claim: str
    region: str
    level: Level
    minutes: int


class OpenIn(Schema):
    """An indexed node's id; or a new node's id with its first fields."""

    node_id: str
    new: NewNodeIn | None = None


def summary_out(draft: Draft, look: drafts.Look | None = None) -> DraftSummaryOut:
    look = look or drafts.Look(draft)
    number = look.revision.number
    under_review = draft.state in (Draft.State.SUBMITTED, Draft.State.APPROVED)
    return DraftSummaryOut(
        public_id=draft.public_id,
        node_id=draft.node_id,
        folder=draft.folder,
        state=DraftState(draft.state),
        base_digest=draft.base_digest,
        revision=number,
        submitted_revision=number if under_review else None,
        contributors=[MemberOut.of(user) for user in look.contributors],
        landing=None if (held := landing.live_landing(draft)) is None else held.public_id,
    )


def draft_out(draft: Draft) -> DraftOut:
    """The draft, each exam question compared with the live index's (M4Q.5)."""
    look = drafts.Look(draft)
    node, problems = look.read
    landed = live.node(draft.node_id)
    pool = {} if landed is None else {question.id: question for question in landed.exam}
    return DraftOut(
        **summary_out(draft, look).dict(),
        node=None if node is None else node_out(node, pool),
        problems=[ProblemOut.of(problem) for problem in problems],
        requests=requests_out(review.sent_back(draft)),
    )


@router.post(
    "",
    response={201: DraftOut, 404: Message, 409: Message, 422: Message},
    summary="Open a draft of a node",
)
def open_draft(request: HttpRequest, body: OpenIn) -> Status[DraftOut]:
    by, new = member(request), body.new
    if new is None:
        draft = drafts.open_existing(body.node_id, by=by)
    else:
        draft = drafts.open_new(
            body.node_id,
            title=new.title,
            claim=new.claim,
            region=new.region,
            level=new.level,
            minutes=new.minutes,
            by=by,
        )
    return Status(201, draft_out(draft))


@router.get("", response=list[DraftSummaryOut], summary="The drafts in one state")
def open_drafts(request: HttpRequest, state: DraftState = DraftState.OPEN) -> list[DraftSummaryOut]:
    """Open drafts by default; `?state=submitted` is the review queue (M4R.6)."""
    return [
        summary_out(draft) for draft in Draft.objects.filter(state=state).order_by("created_at")
    ]


class CreditOut(Schema):
    """A Commons file's credit, before it is kept (M6IM.4)."""

    file: str
    author: str
    source: str
    licence: str
    thumb_url: str


# Before /{public_id}: routes match in the order they are registered.
@router.get("/commons", response={200: CreditOut, 422: Message}, summary="A Commons file's credit")
def commons_credit(request: HttpRequest, link: str) -> CreditOut:
    found = commons.look_up(link)
    return CreditOut(
        file=found.file,
        author=found.author,
        source=found.source,
        licence=found.licence,
        thumb_url=found.thumb_url,
    )


@router.get("/{public_id}", response={200: DraftOut, 404: Message}, summary="A draft")
def read_draft(request: HttpRequest, public_id: UUID) -> DraftOut:
    return draft_out(drafts.get(public_id))


@router.get(
    "/{public_id}/revisions", response={200: list[RevisionOut], 404: Message}, summary="History"
)
def revisions(request: HttpRequest, public_id: UUID) -> list[RevisionOut]:
    made = drafts.get(public_id).revisions.order_by("number").select_related("saved_by")
    return [
        RevisionOut(
            number=revision.number,
            saved_by=None if revision.saved_by is None else MemberOut.of(revision.saved_by),
            saved_at=revision.saved_at,
            change=revision.change,
        )
        for revision in made
    ]


@router.get(
    "/{public_id}/revisions/{number}",
    response={200: FilesOut, 404: Message},
    summary="A revision's files",
)
def revision_files(request: HttpRequest, public_id: UUID, number: int) -> FilesOut:
    revision = drafts.get(public_id).revisions.filter(number=number).first()
    if revision is None:
        raise NoSuchRevision()
    return FilesOut(number=revision.number, texts=revision.texts)


@router.post(
    "/{public_id}/discard",
    response={200: DraftOut, 403: Message, 404: Message, 409: Message},
    summary="Discard a draft",
)
def discard(request: HttpRequest, public_id: UUID) -> DraftOut:
    return draft_out(drafts.discard(drafts.get(public_id), by=member(request)))


# ── The content API's edits (M4W.4; part 7 spec, E4) ────────────────────────────────────────────
# One endpoint takes an edit, the content format's own class, read by its kind; it names the
# revision it was based on and makes one revision, or none. Two routes stay because the server does
# more than edit: an uploaded image's bytes, and an image fetched from Commons.


class SavedOut(Schema):
    draft: DraftOut
    warnings: list[ProblemOut]


class CheckedOut(Schema):
    """A dry run's answer (part 8 spec, K5): whether the save would store the edit, the problems
    that would refuse it, its warnings, and what the composer and the problem tab draw: the edit's
    figure as far as it reads, with what it derives, and the node's problem with its sample."""

    saves: bool
    problems: list[ProblemOut]
    warnings: list[ProblemOut]
    figure: StudioFigureOut | None = None
    problem: NodeProblemOut | None = None


_EDIT_RESPONSES = {200: SavedOut | CheckedOut, 404: Message, 409: Message, 422: Message}


def _closed(value: Any) -> Any:
    """An edit holds its own fields and nothing else, as a model's reply is read."""
    kind = Edit.KINDS.get(str(value.get("kind"))) if isinstance(value, dict) else None
    if kind is not None:
        unknown = set(value) - {each.name for each in dataclass_fields(kind)}
        if unknown:
            raise ValueError(f"a {value['kind']} edit has no field {', '.join(sorted(unknown))}")
    return value


class EditIn(Schema):
    revision: int
    edit: Annotated[AnyEdit, Field(discriminator="kind"), BeforeValidator(_closed)]
    # The composer's AI figure, kept with the save that places it (M5): add-figure or set-figure.
    proposal: FigureAssociationIn | None = None
    # Check the edit as its save would, and store nothing (part 8 spec, K5).
    dry_run: bool = False


def _saved(draft: Draft, saved: drafts.Saved) -> SavedOut:
    return SavedOut(
        draft=draft_out(draft),
        warnings=[ProblemOut.of(problem) for problem in saved.warnings],
    )


@router.post("/{public_id}/edits", response=_EDIT_RESPONSES, summary="Edit a draft")
def edit(request: HttpRequest, public_id: UUID, body: EditIn) -> SavedOut | CheckedOut:
    draft, by = drafts.get(public_id), member(request)
    if body.dry_run:
        return _checked(draft, body, by)
    if body.proposal is None:
        saved = drafts.save(draft, based_on=body.revision, edit=body.edit, by=by)
        return _saved(draft, saved)
    if not isinstance(body.edit, AddFigure | SetFigure):
        raise ProposalElsewhere()
    from code_api.studio import ai_drafting

    association = body.proposal.model_dump(mode="json")
    saved = ai_drafting.save_figure(
        draft, based_on=body.revision, edit=body.edit, by=by, association=association
    )
    return _saved(draft, saved)


def _checked(draft: Draft, body: EditIn, by: User) -> CheckedOut:
    edit = body.edit
    if body.proposal is None:
        checked = drafts.check(draft, based_on=body.revision, edit=edit)
    elif isinstance(edit, AddFigure | SetFigure):
        from code_api.studio import ai_drafting

        association = body.proposal.model_dump(mode="json")
        checked = ai_drafting.check_figure(
            draft, based_on=body.revision, edit=edit, by=by, association=association
        )
    else:
        raise ProposalElsewhere()
    return CheckedOut(
        saves=checked.saves,
        problems=[ProblemOut.of(problem) for problem in checked.problems],
        warnings=[ProblemOut.of(problem) for problem in checked.warnings],
        figure=_figure_of(edit, checked),
        # The problem as the save would store it; none for any other edit, or one refused.
        problem=problem_out(checked.after.problem)
        if isinstance(edit, SetProblem) and checked.after is not None
        else None,
    )


def _figure_of(edit: Edit, checked: drafts.Checked) -> StudioFigureOut | None:
    """The figure an add-figure or set-figure edit makes, as saved, or else as far as its text
    reads; none for any other edit."""
    if not isinstance(edit, AddFigure | SetFigure) or edit.text is None:
        return None
    if checked.after is not None:
        old = {figure.stem for figure in checked.before.figures}
        made = [
            figure
            for figure in checked.after.figures
            if (figure.stem == edit.stem if isinstance(edit, SetFigure) else figure.stem not in old)
        ]
        if made:
            return figure_out(made[0])
    stem = edit.stem if isinstance(edit, SetFigure) else "new"
    drawn = drawable(stem, edit.text, file=f"figures/{stem}.yaml")
    return None if drawn is None else figure_out(drawn)


def _taken(public_id: UUID) -> set[str]:
    """The image names the draft's latest revision holds."""
    return set(drafts.latest(drafts.get(public_id)).images)


def _uploaded(upload: UploadedFile) -> bytes:
    # Read at most one byte over the limit: code-schema then says it is too large.
    return bytes(upload.read(MAX_IMAGE_BYTES + 1))


@router.post("/{public_id}/images", response=_EDIT_RESPONSES, summary="Add an image")
def add_image(
    request: HttpRequest, public_id: UUID, upload: File[UploadedFile], body: Form[str]
) -> SavedOut:
    """An uploaded file and `body`, its edit as JSON (`{revision, edit}`), as one save (M6IM.4):
    an add-image places a new image, under the next free name if the draft holds its name (#355);
    a set-image-record gives a recorded image a new file, which a reviewer sees as changed."""
    sent = Unreadable.read(EditIn, body)
    edit = sent.edit
    if isinstance(edit, AddImage):
        free = free_name(edit.record.file, _taken(public_id))
        edit = replace(edit, record=replace(edit.record, file=free))
    elif not isinstance(edit, SetImageRecord):
        raise ImageElsewhere()
    draft = drafts.get(public_id)
    saved = drafts.save(
        draft,
        based_on=sent.revision,
        edit=edit,
        by=member(request),
        images={edit.record.file: _uploaded(upload)},
    )
    return _saved(draft, saved)


class CommonsIn(Schema):
    revision: int
    link: str
    at: int
    caption: str
    alt: str


# Before /{public_id}/images/{file}: routes match in the order they are registered.
@router.post(
    "/{public_id}/images/commons",
    response={200: SavedOut, 404: Message, 409: Message, 422: Message},
    summary="Add an image from Wikimedia Commons",
)
def add_from_commons(request: HttpRequest, public_id: UUID, body: CommonsIn) -> SavedOut:
    """The file and its credit from Commons, the author's alt text and caption, and its block,
    as one save (M6IM.4)."""
    fetched = commons.fetch(body.link)
    credit = fetched.credit
    file = free_name(credit.file, _taken(public_id))
    record = ImageRecord(
        file=file, alt=body.alt, author=credit.author, source=credit.source, licence=credit.licence
    )
    draft = drafts.get(public_id)
    saved = drafts.save(
        draft,
        based_on=body.revision,
        edit=AddImage(at=body.at, record=record, caption=body.caption),
        by=member(request),
        images={file: fetched.data},
    )
    return _saved(draft, saved)


@router.get(
    "/{public_id}/images/{file}", response={200: None, 404: Message}, summary="An image's file"
)
def image_file(request: HttpRequest, public_id: UUID, file: str) -> HttpResponse:
    """The latest revision's file, for Studio's preview (M6IM.3)."""
    data = drafts.images_of(drafts.latest(drafts.get(public_id))).get(file)
    if data is None:
        raise NoSuchImage(file)
    return HttpResponse(data, content_type=sniff(data) or "application/octet-stream")


@router.get(
    "/{public_id}/exam/{question_id}/drawn",
    response={200: ExamPoolOut, 404: Message, 422: Message},
    summary="An exam question as a test asks it, drawn from a seed",
)
def exam_drawn(
    request: HttpRequest, public_id: UUID, question_id: str, seed: str = "0"
) -> ExamPoolOut:
    """The saved question (M8.6 spec, V6), in the shape a learner's page gets a pool in."""
    drawn = seed_of(seed)
    node = drafts.readable(drafts.get(public_id))
    question = next((q for q in node.exam if q.id == question_id), None)
    if question is None:
        raise NoSuchExamQuestion(question_id)
    return pool_out([draw(question, drawn)], node.level, node)


# ── Verify and the checklist (M4W.5) ─────────────────────────────────────────────────────────────


@router.get(
    "/{public_id}/verify",
    response={200: VerifyOut, 404: Message},
    summary="Check against the graph",
)
def verify(request: HttpRequest, public_id: UUID) -> VerifyOut:
    draft = drafts.get(public_id)
    drafts.need(draft, *LIVE_STATES)
    problems = drafts.Look(draft).problems
    return VerifyOut(
        clean=not any(problem.refuses for problem in problems),
        problems=[ProblemOut.of(problem) for problem in problems],
    )


@router.get(
    "/{public_id}/checklist", response={200: ChecklistOut, 404: Message}, summary="M4's bar"
)
def checklist(request: HttpRequest, public_id: UUID) -> ChecklistOut:
    draft = drafts.get(public_id)
    drafts.need(draft, *LIVE_STATES)
    look = drafts.Look(draft)
    items, problems, by_question = look.checklist, look.problems, look.by_question
    return ChecklistOut(
        passed=all(item.passed for item in items),
        items=[item.out for item in items],
        problems=[ProblemOut.of(problem) for problem in problems],
        questions=[
            QuestionChecksOut(id=question, items=[item.out for item in got])
            for question, got in by_question.items()
        ],
    )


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
    return draft_out(review.submit(draft, revision=body.revision, by=member(request)))


@router.post("/{public_id}/withdraw", response=_ACT_RESPONSES, summary="Withdraw from review")
def withdraw(request: HttpRequest, public_id: UUID) -> DraftOut:
    return draft_out(review.withdraw(drafts.get(public_id), by=member(request)))


@router.post("/{public_id}/approve", response=_ACT_RESPONSES, summary="Approve")
def approve(request: HttpRequest, public_id: UUID, body: ApproveIn) -> DraftOut:
    draft, by = drafts.get(public_id), member(request)
    return draft_out(review.approve(draft, revision=body.revision, reason=body.reason, by=by))


@router.post("/{public_id}/send-back", response=_ACT_RESPONSES, summary="Send back to its author")
def send_back(request: HttpRequest, public_id: UUID, body: SendBackIn) -> DraftOut:
    draft, by = drafts.get(public_id), member(request)
    return draft_out(review.send_back(draft, reason=body.reason, by=by, revision=body.revision))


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


@router.get(
    "/{public_id}/events", response={200: list[EventOut], 404: Message}, summary="The draft's log"
)
def events(request: HttpRequest, public_id: UUID) -> list[EventOut]:
    return [
        EventOut(
            kind=event.kind,
            by=None if event.by is None else MemberOut.of(event.by),
            at=event.at,
            revision=event.revision,
            reason=event.reason,
            self_approved=event.self_approved,
            answered=event.answered,
            wrong=event.wrong,
            blocks=event.blocks,
        )
        for event in history(drafts.get(public_id))
    ]
