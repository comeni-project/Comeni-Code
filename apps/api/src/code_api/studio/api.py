"""The Studio drafts API (M4.4 spec, M4W.4): open, read, list, discard, and the content API's edits;
and review (M4.5 spec, M4R.6): submit, withdraw, reject, approve, send back, the review and the log.

Every route is the team's: `studio(Role.AUTHOR)`, so any author or above (M4W.1). Who may take a
review step past that is `studio.review`'s to say; too low a role is CA0102, as M4.3's gate says.
"""

from collections.abc import Mapping
from dataclasses import replace
from typing import Any, Literal
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from ninja import File, Form, Router, Schema, Status
from ninja.files import UploadedFile

from code_api.accounts.access import member, studio
from code_api.accounts.api import MemberOut
from code_api.accounts.roles import Role
from code_api.content.problems import seed_of
from code_api.content.reads import pool_out
from code_api.content.schemas import ExamPoolOut
from code_api.content.snapshot import node_from_index
from code_api.errors import DomainError, Message, ProblemOut
from code_api.studio import commons, drafts, landing, review
from code_api.studio.ai_schemas import FigureAssociationIn
from code_api.studio.edit_inputs import (
    ExamIn,
    FieldsIn,
    InsertBlockIn,
    LinksIn,
    MoveBlockIn,
    ResourcesIn,
    UpdateBlockIn,
    _exam_question,
    _try_question,
)
from code_api.studio.log import history
from code_api.studio.models import LIVE_STATES, Draft, DraftState
from code_api.studio.schemas import (
    ChecklistOut,
    DraftOut,
    DraftSummaryOut,
    EventOut,
    FilesOut,
    QuestionChecksOut,
    ReviewOut,
    ReviewQuestionOut,
    RevisionOut,
    VerifyOut,
    node_out,
    requests_out,
    review_out,
    review_question_out,
)
from code_schema import ImageBlock, ImageRecord, Level, Link, Resource
from code_schema.edits import (
    add_exam_question,
    add_figure,
    delete_block,
    delete_exam_question,
    insert_block,
    move_block,
    remove_figure,
    remove_image,
    remove_problem,
    set_fields,
    set_figure,
    set_image_record,
    set_links,
    set_problem,
    set_resources,
    update_block,
    update_exam_question,
)
from code_schema.images import MAX_IMAGE_BYTES, free_name, sniff
from code_schema.variants import draw
from code_schema.vocabulary import LinkKind

router = Router(tags=["studio"], auth=studio(Role.AUTHOR))


class NoSuchRevision(DomainError):
    code, status = "CA0209", 404
    says = "No revision has this number."


class NoSuchImage(DomainError):
    code, status = "CA0225", 404

    def __init__(self, file: str) -> None:
        super().__init__(f"This draft has no image {file}.")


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


def summary_out(draft: Draft) -> DraftSummaryOut:
    number = drafts.latest(draft).number
    under_review = draft.state in (Draft.State.SUBMITTED, Draft.State.APPROVED)
    return DraftSummaryOut(
        public_id=draft.public_id,
        node_id=draft.node_id,
        folder=draft.folder,
        state=DraftState(draft.state),
        base_digest=draft.base_digest,
        revision=number,
        submitted_revision=number if under_review else None,
        contributors=[MemberOut.of(user) for user in drafts.contributors(draft)],
        landing=None if (held := landing.live_landing(draft)) is None else held.public_id,
    )


def draft_out(draft: Draft) -> DraftOut:
    """The draft, each exam question compared with the live index's (M4Q.5)."""
    node, problems = drafts.node_of(draft)
    live = node_from_index(draft.node_id)
    pool = {} if live is None else {question.id: question for question in live.exam}
    return DraftOut(
        **summary_out(draft).dict(),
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


# ── The content API's edits (M4W.4) ─────────────────────────────────────────────────────────────
# Each edit names the revision it was based on and makes one revision, or none.


class SavedOut(Schema):
    draft: DraftOut
    warnings: list[ProblemOut]


_EDIT_RESPONSES = {200: SavedOut, 404: Message, 409: Message, 422: Message}


def _edit(
    request: HttpRequest,
    public_id: UUID,
    based_on: int,
    edit: drafts.Edit,
    change: str,
    images: Mapping[str, bytes | None] | None = None,
    ai_figure: dict[str, Any] | None = None,
) -> SavedOut:
    """One save through `drafts.save`."""
    draft, by = drafts.get(public_id), member(request)
    if ai_figure is None:
        saved = drafts.save(
            draft, based_on=based_on, edit=edit, by=by, change=change, images=images
        )
    else:
        from code_api.studio import ai_drafting

        saved = ai_drafting.save_figure(
            draft, based_on=based_on, edit=edit, by=by, change=change, **ai_figure
        )
    return SavedOut(
        draft=draft_out(draft),
        warnings=[ProblemOut.of(problem) for problem in saved.warnings],
    )


@router.patch("/{public_id}/fields", response=_EDIT_RESPONSES, summary="Set fields")
def edit_fields(request: HttpRequest, public_id: UUID, body: FieldsIn) -> SavedOut:
    given = body.dict(exclude={"revision"}, exclude_none=True)
    return _edit(
        request,
        public_id,
        body.revision,
        lambda node: set_fields(node, **given),
        f"set {', '.join(given) or 'nothing'}",
    )


@router.put("/{public_id}/links/{kind}", response=_EDIT_RESPONSES, summary="Replace a link list")
def edit_links(request: HttpRequest, public_id: UUID, kind: LinkKind, body: LinksIn) -> SavedOut:
    links = [Link(node=link.node, reason=link.reason) for link in body.links]
    return _edit(
        request,
        public_id,
        body.revision,
        lambda node: set_links(node, kind, links),
        f"replaced the {kind} links",
    )


@router.post("/{public_id}/blocks", response=_EDIT_RESPONSES, summary="Insert a block")
def insert(request: HttpRequest, public_id: UUID, body: InsertBlockIn) -> SavedOut:
    return _edit(
        request,
        public_id,
        body.revision,
        lambda node: insert_block(node, body.at, body.block, _try_question(body.question)),
        f"inserted a {body.block.kind} block at {body.at}",
    )


@router.put("/{public_id}/blocks/{at}", response=_EDIT_RESPONSES, summary="Update a block")
def update(request: HttpRequest, public_id: UUID, at: int, body: UpdateBlockIn) -> SavedOut:
    return _edit(
        request,
        public_id,
        body.revision,
        lambda node: update_block(node, at, body.block, _try_question(body.question)),
        f"updated block {at}",
    )


@router.post("/{public_id}/blocks/{at}/move", response=_EDIT_RESPONSES, summary="Move a block")
def move(request: HttpRequest, public_id: UUID, at: int, body: MoveBlockIn) -> SavedOut:
    return _edit(
        request,
        public_id,
        body.revision,
        lambda node: move_block(node, at, body.to),
        f"moved block {at} to {body.to}",
    )


@router.delete("/{public_id}/blocks/{at}", response=_EDIT_RESPONSES, summary="Delete a block")
def delete(request: HttpRequest, public_id: UUID, at: int, revision: int) -> SavedOut:
    return _edit(
        request, public_id, revision, lambda node: delete_block(node, at), f"deleted block {at}"
    )


class ImageRecordIn(Schema):
    revision: int
    alt: str
    author: str
    source: str | None = None  # optional (#360)
    licence: str


def _taken(public_id: UUID) -> set[str]:
    """The image names the draft's latest revision holds."""
    return set(drafts.latest(drafts.get(public_id)).images)


def _uploaded(upload: UploadedFile) -> bytes:
    # Read at most one byte over the limit: code-schema then says it is too large.
    return bytes(upload.read(MAX_IMAGE_BYTES + 1))


@router.post("/{public_id}/images", response=_EDIT_RESPONSES, summary="Add an image")
def add_image(
    request: HttpRequest,
    public_id: UUID,
    upload: File[UploadedFile],
    revision: Form[int],
    file: Form[str],
    at: Form[int],
    caption: Form[str],
    alt: Form[str],
    author: Form[str],
    licence: Form[str],
    source: Form[str | None] = None,
) -> SavedOut:
    """An uploaded image: its file, its record and its block at `at`, as one save (M6IM.4); a
    name the draft already holds takes the next free one, so nothing is replaced (#355)."""
    file = free_name(file, _taken(public_id))
    # A form sends a field left empty as "": no source (#360).
    record = ImageRecord(file=file, alt=alt, author=author, source=source or None, licence=licence)
    block = ImageBlock(file=file, caption=caption if caption.endswith("\n") else f"{caption}\n")
    data = _uploaded(upload)
    return _edit(
        request,
        public_id,
        revision,
        lambda node: insert_block(set_image_record(node, record), at, block),
        f"added the image {file}",
        images={file: data},
    )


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
    credit = replace(credit, file=free_name(credit.file, _taken(public_id)))
    record = ImageRecord(
        file=credit.file,
        alt=body.alt,
        author=credit.author,
        source=credit.source,
        licence=credit.licence,
    )
    caption = body.caption if body.caption.endswith("\n") else f"{body.caption}\n"
    block = ImageBlock(file=credit.file, caption=caption)
    return _edit(
        request,
        public_id,
        body.revision,
        lambda node: insert_block(set_image_record(node, record), body.at, block),
        f"added the image {credit.file} from Commons",
        images={credit.file: fetched.data},
    )


@router.post(
    "/{public_id}/images/{file}/file", response=_EDIT_RESPONSES, summary="Replace an image's file"
)
def replace_image_file(
    request: HttpRequest,
    public_id: UUID,
    file: str,
    upload: File[UploadedFile],
    revision: Form[int],
) -> SavedOut:
    return _edit(
        request,
        public_id,
        revision,
        lambda node: node,
        f"replaced the image {file}",
        images={file: _uploaded(upload)},
    )


@router.put(
    "/{public_id}/images/{file}", response=_EDIT_RESPONSES, summary="Edit an image's record"
)
def edit_image(request: HttpRequest, public_id: UUID, file: str, body: ImageRecordIn) -> SavedOut:
    record = ImageRecord(
        file=file, alt=body.alt, author=body.author, source=body.source, licence=body.licence
    )
    return _edit(
        request,
        public_id,
        body.revision,
        lambda node: set_image_record(node, record),
        f"edited the image {file}",
    )


@router.delete("/{public_id}/images/{file}", response=_EDIT_RESPONSES, summary="Remove an image")
def delete_image(request: HttpRequest, public_id: UUID, file: str, revision: int) -> SavedOut:
    """The image whole: its block, its record and its file, as one save (M6IM.3)."""
    return _edit(
        request,
        public_id,
        revision,
        lambda node: remove_image(node, file),
        f"removed the image {file}",
        images={file: None},
    )


class AddFigureIn(Schema):
    """A new figure: its whole file (`text`, from the composer, M6CO.2), or a `component` and
    `alt` for its starter; never both. Its block's caption either way. Placed at `at` in the
    body, or made for a `question` it answers instead, with no block (M6.6b spec, M6FA.7)."""

    revision: int
    at: int | None = None
    question: str | None = None
    caption: str = ""
    component: str | None = None
    alt: str | None = None
    text: str | None = None
    ai_proposal: FigureAssociationIn | None = None


class FigureTextIn(Schema):
    revision: int
    text: str  # the file as written, kept byte for byte (M6FG.5)
    ai_proposal: FigureAssociationIn | None = None


@router.post("/{public_id}/figures", response=_EDIT_RESPONSES, summary="Add a figure")
def add_a_figure(request: HttpRequest, public_id: UUID, body: AddFigureIn) -> SavedOut:
    """The figure's file under a free stem, and its block at `at`, as one save."""
    return _edit(
        request,
        public_id,
        body.revision,
        lambda node: add_figure(
            node,
            body.at,
            body.component,
            alt=body.alt,
            text=body.text,
            caption=body.caption,
            question=body.question,
        ),
        f"added a {body.component} figure" if body.component else "added a figure",
        ai_figure=None
        if body.ai_proposal is None
        else {
            "association": body.ai_proposal.model_dump(mode="json"),
            "target": "figure/new",
            "at": body.at,
            "question": body.question,
        },
    )


@router.put("/{public_id}/figures/{stem}", response=_EDIT_RESPONSES, summary="Set a figure's file")
def set_a_figure(request: HttpRequest, public_id: UUID, stem: str, body: FigureTextIn) -> SavedOut:
    return _edit(
        request,
        public_id,
        body.revision,
        lambda node: set_figure(node, stem, body.text),
        f"changed the figure {stem}",
        ai_figure=None
        if body.ai_proposal is None
        else {
            "association": body.ai_proposal.model_dump(mode="json"),
            "target": f"figure/{stem}",
            "at": None,
            "question": None,
        },
    )


@router.delete("/{public_id}/figures/{stem}", response=_EDIT_RESPONSES, summary="Remove a figure")
def remove_a_figure(request: HttpRequest, public_id: UUID, stem: str, revision: int) -> SavedOut:
    """The figure whole: its file, its blocks, a try question's figure and each stem's."""
    return _edit(
        request,
        public_id,
        revision,
        lambda node: remove_figure(node, stem),
        f"removed the figure {stem}",
    )


@router.get(
    "/{public_id}/images/{file}", response={200: None, 404: Message}, summary="An image's file"
)
def image_file(request: HttpRequest, public_id: UUID, file: str) -> HttpResponse:
    """The latest revision's file, for Studio's preview (M6IM.3)."""
    data = drafts.images_of(drafts.latest(drafts.get(public_id))).get(file)
    if data is None:
        raise NoSuchImage(file)
    return HttpResponse(data, content_type=sniff(data) or "application/octet-stream")


@router.put("/{public_id}/resources", response=_EDIT_RESPONSES, summary="Replace the resources")
def edit_resources(request: HttpRequest, public_id: UUID, body: ResourcesIn) -> SavedOut:
    resources = [Resource(**resource.dict()) for resource in body.resources]
    return _edit(
        request,
        public_id,
        body.revision,
        lambda node: set_resources(node, resources),
        "replaced the resources",
    )


class ProblemIn(Schema):
    revision: int
    text: str


@router.put("/{public_id}/problem", response=_EDIT_RESPONSES, summary="Set the node's problem")
def set_the_problem(request: HttpRequest, public_id: UUID, body: ProblemIn) -> SavedOut:
    """problem.yaml whole, kept as written, its block added when the body has none (M6PR.6)."""
    return _edit(
        request,
        public_id,
        body.revision,
        lambda node: set_problem(node, body.text),
        "set the problem",
    )


@router.delete("/{public_id}/problem", response=_EDIT_RESPONSES, summary="Remove the problem")
def remove_the_problem(request: HttpRequest, public_id: UUID, revision: int) -> SavedOut:
    """problem.yaml and its block, gone together."""
    return _edit(request, public_id, revision, remove_problem, "removed the problem")


@router.post("/{public_id}/exam", response=_EDIT_RESPONSES, summary="Add an exam question")
def exam_add(request: HttpRequest, public_id: UUID, body: ExamIn) -> SavedOut:
    return _edit(
        request,
        public_id,
        body.revision,
        lambda node: add_exam_question(node, _exam_question(body.question)),
        f"added exam question {body.question.id}",
    )


@router.put(
    "/{public_id}/exam/{question_id}", response=_EDIT_RESPONSES, summary="Update an exam question"
)
def exam_update(request: HttpRequest, public_id: UUID, question_id: str, body: ExamIn) -> SavedOut:
    return _edit(
        request,
        public_id,
        body.revision,
        lambda node: update_exam_question(node, question_id, _exam_question(body.question)),
        f"updated exam question {question_id}",
    )


@router.delete(
    "/{public_id}/exam/{question_id}", response=_EDIT_RESPONSES, summary="Delete an exam question"
)
def exam_delete(request: HttpRequest, public_id: UUID, question_id: str, revision: int) -> SavedOut:
    return _edit(
        request,
        public_id,
        revision,
        lambda node: delete_exam_question(node, question_id),
        f"deleted exam question {question_id}",
    )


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
    shown = node_out(node)
    return pool_out([draw(question, drawn)], shown.level, shown.figures, shown.images)


# ── Verify and the checklist (M4W.5) ─────────────────────────────────────────────────────────────


@router.get(
    "/{public_id}/verify",
    response={200: VerifyOut, 404: Message},
    summary="Check against the graph",
)
def verify(request: HttpRequest, public_id: UUID) -> VerifyOut:
    draft = drafts.get(public_id)
    drafts.need(draft, *LIVE_STATES)
    problems = drafts.verify(draft)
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
    items, problems, by_question = drafts.checks(draft)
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
