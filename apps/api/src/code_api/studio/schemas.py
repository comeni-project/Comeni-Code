"""What the Studio drafts API answers (M4.4 spec, M4W.4). Studio sees everything about a node,
answers and the exam pool included: it is the team's, behind `studio(min_role)`."""

import logging
from collections.abc import Mapping
from datetime import datetime
from typing import Any, Literal, cast
from uuid import UUID

from ninja import Schema

from code_api.accounts.api import MemberOut
from code_api.content.problems import shown
from code_api.content.schemas import FigureOut, ProblemShownOut
from code_api.drafts.services import DraftState
from code_api.errors import ItemOut, ProblemOut
from code_api.studio.keys import Key, Pictured
from code_api.studio.models import LandingState
from code_api.studio.review import Answered, Reviewed, SentBack, Sheet, question_of
from code_schema import (
    Block,
    ChoiceAnswer,
    ExamQuestion,
    FigureAnswer,
    FigureFile,
    ImageRecord,
    Level,
    Link,
    Node,
    NumberAnswer,
    OrderAnswer,
    Resource,
    SequenceAnswer,
    TryQuestion,
    Varied,
)
from code_schema.answers import AnswerKind
from code_schema.blocks import AnyBlock
from code_schema.problem_file import ProblemFile
from code_schema.provenance import Provenance

log = logging.getLogger(__name__)


class StudioFigureOut(FigureOut):
    """A figure as the workbench edits it: read, and its file's text as written (M6FG.5)."""

    text: str


def figure_out(figure: FigureFile, *, keyed: bool = True) -> StudioFigureOut:
    return StudioFigureOut.of(figure, keyed=keyed, text=figure.text)


class MappedMistakeOut(Schema):
    name: str
    callout: str


class NodeProblemOut(ProblemShownOut):
    """A node's problem as Studio edits it (M6PR.6): its file as written, and what the page shows
    of it (M6LP.5), the sample computed from its seed. No version: a draft is in no index. The
    rationale and which mistake names which callout are for Review (M6PB.6), never a learner."""

    text: str
    rationale: str
    mistakes: list[MappedMistakeOut]


def problem_out(problem: ProblemFile | None) -> NodeProblemOut | None:
    if problem is None:
        return None
    return NodeProblemOut(
        **shown(problem).model_dump(),
        text=problem.text,
        rationale=problem.rationale,
        mistakes=[
            MappedMistakeOut(name=name, callout=callout)
            for name, callout in problem.mistakes.items()
        ],
    )


class KitMistakeOut(Schema):
    name: str
    says: str


class QuestionKitOut(Schema):
    """A question kit, as the exam builder offers it (M8.6 spec, V6)."""

    name: str
    kind: AnswerKind
    about: str
    slots: list[str]
    params_schema: dict[str, Any]
    example: dict[str, Any]


class ProblemKitOut(Schema):
    """A problem kit as the builder offers it (M6PB.4)."""

    name: str
    rung: int
    about: str
    params_schema: dict[str, Any]  # `schema` would shadow pydantic's own
    mistakes: list[KitMistakeOut]
    example: dict[str, Any]
    sample_dataset: str
    sample_output: str


class DraftNodeOut(Schema):
    provenance: Provenance | None = None

    title: str
    claim: str
    region: str
    level: Level
    minutes: int
    needs: list[Link]
    goes_deeper: list[Link]
    related: list[Link]
    blocks: list[AnyBlock]
    resources: list[Resource]
    questions: list[TryQuestion]
    exam: list[ExamQuestion]
    approved: list[str] = []  # the exam questions the live index holds unchanged (M4Q.5)
    images: list[ImageRecord] = []  # each file's credit (M6.3 spec, M6IM.1)
    figures: list[StudioFigureOut] = []  # each figure file, read, with its text (M6FG.5)
    problem: NodeProblemOut | None = None  # problem.yaml and its computed sample (M6PR.6)


class DraftSummaryOut(Schema):
    public_id: UUID
    node_id: str
    folder: str
    state: DraftState
    base_digest: str
    revision: int
    # The revision under review or approved; null while open or discarded (M4R.6).
    submitted_revision: int | None
    contributors: list[MemberOut]
    # The live landing the draft is in, if any (M4.6 spec, M4L.5).
    landing: UUID | None = None


class RequestOut(Schema):
    key: str
    kind: str
    note: str
    now: str | None  # its key in the latest revision; null when the author deleted that block


class RequestsOut(Schema):
    """The last send back, while the draft has not been submitted again (M4.9a spec, M4V.4)."""

    by: MemberOut | None
    at: datetime
    reason: str
    items: list[RequestOut]


def requests_out(back: SentBack | None) -> RequestsOut | None:
    if back is None:
        return None
    return RequestsOut(
        by=None if back.event.by is None else MemberOut.of(back.event.by),
        at=back.event.at,
        reason=back.event.reason,
        items=[
            RequestOut(key=v.key, kind=v.kind, note=v.note, now=back.now.get(v.key))
            for v in back.requests
        ],
    )


class DraftOut(DraftSummaryOut):
    """The node, or null with `problems` when its latest revision no longer reads against the
    index's registries (#173)."""

    node: DraftNodeOut | None
    problems: list[ProblemOut]
    requests: RequestsOut | None = None


class RevisionOut(Schema):
    number: int
    saved_by: MemberOut | None
    saved_at: datetime
    change: str


class FilesOut(Schema):
    """A revision's text files by their path in its folder, exactly as they would land."""

    number: int
    texts: dict[str, str]


def node_out(node: Node, live: Mapping[str, ExamQuestion] | None = None) -> DraftNodeOut:
    held = live or {}
    return DraftNodeOut(
        provenance=node.provenance,
        title=node.title,
        claim=node.claim,
        region=node.region,
        level=node.level,
        minutes=node.minutes,
        needs=list(node.needs),
        goes_deeper=list(node.goes_deeper),
        related=list(node.related),
        blocks=list(node.blocks),
        resources=list(node.resources),
        questions=list(node.questions),
        exam=list(node.exam),
        approved=[q.id for q in node.exam if held.get(q.id) == q],
        images=list(node.images),
        figures=[figure_out(figure) for figure in node.figures],
        problem=problem_out(node.problem),
    )


class VerifyOut(Schema):
    """`clean` when no problem refuses; warnings may still be listed (M4W.5)."""

    clean: bool
    problems: list[ProblemOut]


class QuestionChecksOut(Schema):
    """One exam question's checks (M4P.4)."""

    id: str
    items: list[ItemOut]


class ChecklistOut(Schema):
    """The checklist, the problems behind it and each exam question's checks, so Checks is one
    request (M4K.6, M4P.4)."""

    passed: bool
    items: list[ItemOut]
    problems: list[ProblemOut] = []
    questions: list[QuestionChecksOut] = []


# ── Review (M4.5 spec, M4R.6) ────────────────────────────────────────────────────────────────────


class ReviewQuestionOut(Schema):
    """One question of the submitted revision, as its reviewer sees it: the key and rationale only
    once they have answered it (M4R.4). A choice is answered by its option's index."""

    id: str
    pool: Literal["try", "exam"]
    kind: AnswerKind
    ask: str  # an exam question's title
    stem: list[AnyBlock]  # an exam question's stem; a try question has none
    options: list[str] | None
    # Each option's figure, by stem, where it is one (M6FA.3); the text is then "".
    option_figures: list[str | None] | None = None
    # The figure a figure question is answered by, and once answered its right selections.
    figure: str | None = None
    right_selections: list[list[str]] | None = None
    unit: str
    # An order's steps by their text, not as written; once answered, `right_steps` (#264).
    steps: list[str] | None
    hints: list[str]  # a try question's; an exam question has none
    given: Any
    right: bool | None
    right_option: int | None
    right_steps: list[str] | None
    value: float | int | str | None
    tolerance: float | int | None
    rationale: str | None
    variants: Varied | None = None  # it varies: what is asked is its first drawing (M8.6)


def review_question_out(answered: Answered) -> ReviewQuestionOut:
    question = answered.asked.question
    shown = answered.given is not None
    right_option = tolerance = None
    value: float | int | str | None = None
    texts: list[str] | None = None
    figures: list[str | None] | None = None
    figure: str | None = None
    selections: list[list[str]] | None = None
    steps: list[str] | None = None
    right_steps: list[str] | None = None
    unit = ""
    match question.answer:
        case ChoiceAnswer(options=options):
            texts = [option.text for option in options]
            figures = [option.figure for option in options]
            if shown:
                right_option = next(i for i, option in enumerate(options) if option.right)
        case NumberAnswer(value=key, unit=unit, tolerance=within):
            if shown:
                value, tolerance = key, within
        case SequenceAnswer(value=typed):
            if shown:
                value = typed
        case OrderAnswer(steps=written):
            steps = sorted(written, key=str.casefold)
            if shown:
                right_steps = list(written)
        case FigureAnswer(figure=stem, accept=accept):
            figure = stem
            if shown:
                selections = [list(selection) for selection in accept]
    exam = isinstance(question, ExamQuestion)
    return ReviewQuestionOut(
        id=answered.asked.id,
        pool=answered.asked.pool,
        kind=question.kind,
        ask=question.title if exam else question.ask,  # type: ignore[union-attr]
        stem=list(question.stem) if exam else [],  # type: ignore[union-attr]
        options=texts,
        option_figures=figures,
        figure=figure,
        right_selections=selections,
        unit=unit,
        steps=steps,
        hints=[] if exam else list(question.hints),  # type: ignore[union-attr]
        given=answered.given,
        right=answered.right,
        right_option=right_option,
        right_steps=right_steps,
        value=value,
        tolerance=tolerance,
        rationale=question.rationale if shown else None,
        variants=answered.asked.varied,
    )


class ReviewFieldsOut(Schema):
    """The `node` key's content: the node's own fields and its links (M4V.1)."""

    title: str
    claim: str
    region: str
    level: Level
    minutes: int
    needs: list[Link]
    goes_deeper: list[Link]
    related: list[Link]


class ReviewContentOut(Schema):
    """A key's content, by kind (M4V.4); a question's key only once answered."""

    fields: ReviewFieldsOut | None
    block: AnyBlock | None
    resource: Resource | None
    question: ReviewQuestionOut | None
    image: ImageRecord | None = None  # an image key's record, drawn as the page draws it
    figures: list[StudioFigureOut] = []  # the figures a key shows, with their files (M6FG.5)
    problem: NodeProblemOut | None = None  # the problem key's file and sample (M6PR.6)


class JudgePartOut(Schema):
    score: int
    reason: str


class JudgeScoreOut(Schema):
    overall: int
    version: str
    model: str
    parts: dict[str, JudgePartOut]


class ReviewItemOut(ReviewContentOut):
    """One key of your review (M4V.4): its content, your verdict and note, and what it was before
    this draft when it changed (M4.9b spec, M4RS.2)."""

    key: str
    kind: str
    verdict: str | None
    note: str
    score: JudgeScoreOut | None = None
    score_agreement: bool | None = None
    change: str  # new, changed or same, against the live index
    before: ReviewContentOut | None


class QueueKeyOut(Schema):
    key: str
    kind: str
    label: str
    verdict: str | None
    answered: bool | None  # a question's: whether you answered it; null for other keys
    score: int | None = None
    score_agreement: bool | None = None


class QueuedDraftOut(Schema):
    """A draft in the review queue (M4.9b spec, M4RS.1): its keys and your verdicts, no content."""

    public_id: UUID
    node_id: str
    title: str
    revision: int
    submitted_at: datetime
    contributors: list[MemberOut]
    reads: bool
    keys: list[QueueKeyOut]


class ReviewOut(Schema):
    provenance: Provenance | None = None
    revision: int
    items: list[ReviewItemOut]


def _fields_out(node: Node) -> ReviewFieldsOut:
    return ReviewFieldsOut(
        title=node.title,
        claim=node.claim,
        region=node.region,
        level=node.level,
        minutes=node.minutes,
        needs=list(node.needs),
        goes_deeper=list(node.goes_deeper),
        related=list(node.related),
    )


def _content(key: Key, given: object | None) -> ReviewContentOut:
    """`given` is the reviewer's answer to the current question: the before's key shows only once
    there is one (M4RS.2)."""
    content = key.content
    try:
        asked = question_of(key)
    except Exception:  # noqa: BLE001 — a landed question whose kit is gone; the review still reads
        log.exception("the question %s cannot be drawn", key.key)
        asked = None
    block = content.block if isinstance(content, Pictured) else content
    record = content.record if isinstance(content, Pictured) else None
    return ReviewContentOut(
        fields=_fields_out(content) if isinstance(content, Node) else None,
        block=block if isinstance(block, Block) else None,
        resource=content if isinstance(content, Resource) else None,
        question=None if asked is None else review_question_out(Answered(asked, given, None)),
        image=record,
        figures=[
            figure_out(figure, keyed=asked is None or given is not None)
            for figure in (*key.figures, *(() if asked is None else asked.figures))
        ],
        problem=problem_out(content) if isinstance(content, ProblemFile) else None,
    )


def _review_item_out(item: Reviewed) -> ReviewItemOut:
    given = None if item.answered is None else item.answered.given
    now = _content(item.key, given)
    return ReviewItemOut(
        fields=now.fields,
        block=now.block,
        resource=now.resource,
        image=now.image,
        figures=now.figures,
        # the current question keeps its graded answer
        question=None if item.answered is None else review_question_out(item.answered),
        key=item.key.key,
        kind=item.key.kind,
        verdict=item.verdict,
        note=item.note,
        score=cast(JudgeScoreOut | None, item.score),
        score_agreement=item.score_agreement,
        change=item.change,
        before=None if item.before is None else _content(item.before, given),
    )


def review_out(sheet: Sheet) -> ReviewOut:
    node = next((i.key.content for i in sheet.items if isinstance(i.key.content, Node)), None)
    return ReviewOut(
        revision=sheet.revision,
        items=[_review_item_out(i) for i in sheet.items],
        provenance=None if node is None else node.provenance,
    )


class EventOut(Schema):
    """One entry of a draft's log (M4R.5)."""

    kind: str
    by: MemberOut | None
    at: datetime
    revision: int | None
    reason: str
    self_approved: bool
    answered: int | None
    wrong: int | None
    blocks: int | None


# ── Landing (M4.6 spec, M4L.5) ──────────────────────────────────────────────────────────────────


class LandingEntryOut(Schema):
    draft: UUID
    node_id: str
    revision: int
    live: bool
    dropped_code: str
    dropped_reason: str


class LandingOut(Schema):
    public_id: UUID
    state: LandingState
    started_by: MemberOut | None
    started_at: datetime
    main_head: str
    branch: str
    pull_number: int | None
    pull_url: str
    reason: str
    landed: bool  # merged, and every draft it kept is in the index (M4.9c, M4LS.1)
    entries: list[LandingEntryOut]


class FileChangeOut(Schema):
    file: str  # node, body or exam
    change: str  # new, changed or removed


class ReadyDraftOut(Schema):
    """An approved draft no landing holds, as Land lists it (M4.9c spec, M4LS.1)."""

    public_id: UUID
    node_id: str
    folder: str
    revision: int
    region: str  # its name; empty when the draft no longer reads against the index
    approved_by: MemberOut | None
    self_approved: bool
    files: list[FileChangeOut]  # only the files that change, in node, body, exam order
    needs: list[str]  # live drafts of new nodes its links name: land them with it (M6LD.3)


class LinkTargetOut(Schema):
    """A node a link may name: a landed node, or a live draft of a new one (M6.1 spec, M6LD.4)."""

    id: str
    title: str
    draft: bool


# ── The index (M4.7 spec, M4F.5) ────────────────────────────────────────────────────────────────


class BuildOut(Schema):
    commit: str
    digest: str
    outcome: str
    node_count: int
    created_at: datetime
    problems: list[str]


class RegionChoiceOut(Schema):
    id: str
    name: str


class IndexOut(Schema):
    live: BuildOut | None
    latest: BuildOut | None
    main_head: str | None
    checked_at: datetime | None
    behind: bool
    follow_seconds: int  # how often the worker follows main (FOLLOW_SECONDS)
    # The regions a node can be in, in regions.yaml's order, for the workbench (M4K.6).
    regions: list[RegionChoiceOut]
