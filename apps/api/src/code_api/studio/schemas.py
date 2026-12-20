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
from code_api.content.schemas import (
    AnyBlockOut,
    BlockOut,
    CalloutBlockOut,
    ExampleBlockOut,
    FigureBlockOut,
    FigureOut,
    FigureSourceOut,
    ImageBlockOut,
    ImageRecordOut,
    MathBlockOut,
    ProblemBlockOut,
    ProblemShownOut,
    SequenceBlockOut,
    TextBlockOut,
    TryBlockOut,
)
from code_api.studio.keys import Key, Pictured
from code_api.studio.models import DraftState, LandingState
from code_api.studio.review import Answered, Reviewed, SentBack, Sheet, question_of
from code_figures import derived
from code_schema import (
    Answer,
    Block,
    Callout,
    ChoiceAnswer,
    Example,
    ExamQuestion,
    Figure,
    FigureAnswer,
    FigureFile,
    Image,
    Level,
    Math,
    Node,
    NumberAnswer,
    OrderAnswer,
    Problem,
    Resource,
    SequenceAnswer,
    SequenceBlock,
    Text,
    Try,
    TryQuestion,
    Varied,
)
from code_schema.blocks import ProblemBlock
from code_schema.problem_file import ProblemFile
from code_schema.vocabulary import AnswerKind, Display, ResourceKind

log = logging.getLogger(__name__)


class LinkOut(Schema):
    node: str
    reason: str


class StudioResourceOut(Schema):
    kind: ResourceKind
    provider: str
    url: str
    video: str
    part: str
    covers: str
    licence: str
    display: Display
    level: Level


class StudioOptionOut(Schema):
    text: str
    right: bool
    misconception: str
    plain: bool
    figure: str | None = None  # a figure's stem, drawn as the option (M6FA.3)


class StudioQuestionOut(Schema):
    """A try question; `options` for a choice, `answer` with unit and tolerance for a number, or
    as text with `accept` and `exact` for a sequence; `steps` for an order (M4Q.5)."""

    id: str
    kind: AnswerKind
    ask: str
    options: list[StudioOptionOut] | None
    answer: float | int | str | None
    unit: str
    tolerance: float | int | None
    accept: list[str]
    exact: bool
    steps: list[str] | None
    hints: list[str]
    rationale: str
    figure: str | None = None  # a figure's stem, drawn above the ask (M6FG.1)


class StudioFigureOut(FigureOut):
    """A figure as the workbench edits it: read, and its file's text as written (M6FG.5)."""

    text: str


class VariantsOut(Schema):
    """The kit a question is drawn by, and the params it draws within (M8.6 spec, V1)."""

    kit: str
    params: dict[str, Any]


def variants_out(answer: Answer) -> VariantsOut | None:
    return (
        VariantsOut(kit=answer.kit, params=dict(answer.params))
        if isinstance(answer, Varied)
        else None
    )


class StudioExamQuestionOut(Schema):
    """An exam question as the builder edits it (M4Q.5): its stem as blocks and as the text the
    file holds, and whether the live index holds it unchanged."""

    id: str
    kind: AnswerKind
    title: str
    claim: str
    stem: list[BlockOut]
    stem_text: str
    state: Literal["approved", "draft"]
    level: Level | None
    options: list[StudioOptionOut] | None
    answer: float | int | str | None
    unit: str
    tolerance: float | int | None
    accept: list[str]
    exact: bool
    steps: list[str] | None
    rationale: str
    variants: VariantsOut | None = None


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
    provenance: dict[str, Any] | None = None

    title: str
    claim: str
    region: str
    level: Level
    minutes: int
    needs: list[LinkOut]
    goes_deeper: list[LinkOut]
    related: list[LinkOut]
    blocks: list[BlockOut]
    resources: list[StudioResourceOut]
    questions: list[StudioQuestionOut]
    exam: list[StudioExamQuestionOut]
    images: list[ImageRecordOut] = []  # each file's credit (M6.3 spec, M6IM.1)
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
    """A revision's files, exactly as they would land; `exam_yaml` is empty without a pool."""

    number: int
    node_yaml: str
    body_md: str
    exam_yaml: str


class ProblemOut(Schema):
    """One problem, as `code-schema validate` reports it; `text` is its printed line."""

    file: str
    line: int | None
    field: str | None
    code: str
    message: str
    text: str
    question: str | None = None  # the question it was found in (M4P.2)

    @staticmethod
    def of(problem: Problem) -> ProblemOut:
        return ProblemOut(
            file=problem.file,
            line=problem.line,
            field=problem.field,
            code=problem.code,
            message=problem.message,
            text=str(problem),
            question=problem.question,
        )


class ItemOut(Schema):
    rule: str
    passed: bool
    detail: str


class RefusedOut(Schema):
    """A refusal: why, every problem the draft's files would have (M4W.3), and for a checklist
    that fails, its items (M4.5 spec, M4R.6)."""

    detail: str
    code: str
    problems: list[ProblemOut]
    items: list[ItemOut] = []


def _answer_out(answer: Answer) -> dict[str, object]:
    """Each kind fills its own fields; the rest are empty (M4Q.5)."""
    empty: dict[str, object] = {
        "options": None,
        "answer": None,
        "unit": "",
        "tolerance": None,
        "accept": [],
        "exact": False,
        "steps": None,
    }
    match answer:
        case ChoiceAnswer(options=options):
            return empty | {
                "options": [
                    StudioOptionOut(
                        text=o.text,
                        right=o.right,
                        misconception=o.misconception,
                        plain=o.plain,
                        figure=o.figure,
                    )
                    for o in options
                ]
            }
        case NumberAnswer(value=value, unit=unit, tolerance=tolerance):
            return empty | {"answer": value, "unit": unit, "tolerance": tolerance}
        case SequenceAnswer(value=text, accept=accept, exact=exact):
            return empty | {"answer": text, "accept": list(accept), "exact": exact}
        case OrderAnswer(steps=steps):
            return empty | {"steps": list(steps)}
        case FigureAnswer() | Varied():
            return empty  # its figure or its kit computes it (M6FA.3, M8.6 V1)


def _block_out(block: Block) -> AnyBlockOut:
    match block:
        case Text(markdown=markdown):
            return TextBlockOut(kind="text", markdown=markdown)
        case Callout(kind=kind, title=title, markdown=markdown):
            return CalloutBlockOut(kind="callout", callout=kind, title=title, markdown=markdown)
        case Try(question=question):
            return TryBlockOut(kind="try", question=question)
        case SequenceBlock(letters=letters):
            return SequenceBlockOut(kind="sequence", letters=letters)
        case Math(tex=tex):
            return MathBlockOut(kind="math", tex=tex)
        case Example(title=title, markdown=markdown):
            return ExampleBlockOut(kind="example", title=title, markdown=markdown)
        case Image(file=file, caption=caption):
            return ImageBlockOut(kind="image", file=file, caption=caption)
        case Figure(file=file, caption=caption):
            return FigureBlockOut(kind="figure", file=file, caption=caption)
        case ProblemBlock():
            return ProblemBlockOut(kind="problem")


def _question_out(question: TryQuestion) -> StudioQuestionOut:
    return StudioQuestionOut(
        id=question.id,
        kind=question.kind,
        ask=question.ask,
        hints=list(question.hints),
        rationale=question.rationale,
        figure=question.figure,
        **_answer_out(question.answer),  # type: ignore[arg-type]
    )


def figure_out(figure: FigureFile, *, keyed: bool = True) -> StudioFigureOut:
    """`keyed`: with what a task makes right (`derived.answer`); a reviewer's question figure goes
    without it until they answer, as `right_selections` does (#414)."""
    derived_values = derived(figure.component, figure.data, figure.interact)
    if not keyed:
        derived_values.pop("answer", None)
    return StudioFigureOut(
        stem=figure.stem,
        component=figure.component,
        alt=figure.alt,
        data=dict(figure.data),
        derived=derived_values,
        source=None
        if figure.source is None
        else FigureSourceOut(title=figure.source.title, url=figure.source.url),
        interact=None if figure.interact is None else dict(figure.interact),
        text=figure.text,
    )


def _exam_out(question: ExamQuestion, live: Mapping[str, ExamQuestion]) -> StudioExamQuestionOut:
    """Approved when the live index holds this question unchanged; else a draft (M4Q.5)."""
    return StudioExamQuestionOut(
        id=question.id,
        kind=question.kind,
        title=question.title,
        claim=question.claim,
        stem=[_block_out(block) for block in question.blocks],
        stem_text=question.stem,
        state="approved" if live.get(question.id) == question else "draft",
        level=question.level,
        rationale=question.rationale,
        variants=variants_out(question.answer),
        **_answer_out(question.answer),  # type: ignore[arg-type]
    )


def _resource_out(r: Resource) -> StudioResourceOut:
    return StudioResourceOut(
        kind=r.kind,
        provider=r.provider,
        url=r.url,
        video=r.video,
        part=r.part,
        covers=r.covers,
        licence=r.licence,
        display=r.display,
        level=r.level,
    )


def node_out(node: Node, live: Mapping[str, ExamQuestion] | None = None) -> DraftNodeOut:
    return DraftNodeOut(
        provenance=node.provenance,
        title=node.title,
        claim=node.claim,
        region=node.region,
        level=node.level,
        minutes=node.minutes,
        needs=[LinkOut(node=link.node, reason=link.reason) for link in node.needs],
        goes_deeper=[LinkOut(node=link.node, reason=link.reason) for link in node.goes_deeper],
        related=[LinkOut(node=link.node, reason=link.reason) for link in node.related],
        blocks=[_block_out(block) for block in node.blocks],
        resources=[_resource_out(r) for r in node.resources],
        questions=[_question_out(question) for question in node.questions],
        exam=[_exam_out(question, live or {}) for question in node.exam],
        images=[
            ImageRecordOut(
                file=i.file, alt=i.alt, author=i.author, source=i.source, licence=i.licence
            )
            for i in node.images
        ],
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
    stem: list[BlockOut]  # an exam question's stem; a try question has none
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
    variants: VariantsOut | None = None  # it varies: what is asked is its first drawing (M8.6)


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
        stem=[_block_out(block) for block in question.blocks] if exam else [],  # type: ignore[union-attr]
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
        variants=None if answered.asked.varied is None else variants_out(answered.asked.varied),
    )


class ReviewFieldsOut(Schema):
    """The `node` key's content: the node's own fields and its links (M4V.1)."""

    title: str
    claim: str
    region: str
    level: Level
    minutes: int
    needs: list[LinkOut]
    goes_deeper: list[LinkOut]
    related: list[LinkOut]


class ReviewContentOut(Schema):
    """A key's content, by kind (M4V.4); a question's key only once answered."""

    fields: ReviewFieldsOut | None
    block: BlockOut | None
    resource: StudioResourceOut | None
    question: ReviewQuestionOut | None
    image: ImageRecordOut | None = None  # an image key's record, drawn as the page draws it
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
    provenance: dict[str, Any] | None = None
    revision: int
    items: list[ReviewItemOut]


def _fields_out(node: Node) -> ReviewFieldsOut:
    return ReviewFieldsOut(
        title=node.title,
        claim=node.claim,
        region=node.region,
        level=node.level,
        minutes=node.minutes,
        needs=[LinkOut(node=link.node, reason=link.reason) for link in node.needs],
        goes_deeper=[LinkOut(node=link.node, reason=link.reason) for link in node.goes_deeper],
        related=[LinkOut(node=link.node, reason=link.reason) for link in node.related],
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
    block = None
    if isinstance(content, Text | Callout | SequenceBlock | Math | Example | Figure):
        block = _block_out(content)
    elif isinstance(content, Pictured):
        block = _block_out(content.block)
    record = content.record if isinstance(content, Pictured) else None
    return ReviewContentOut(
        fields=_fields_out(content) if isinstance(content, Node) else None,
        block=block,
        resource=_resource_out(content) if isinstance(content, Resource) else None,
        question=None if asked is None else review_question_out(Answered(asked, given, None)),
        image=None
        if record is None
        else ImageRecordOut(
            file=record.file,
            alt=record.alt,
            author=record.author,
            source=record.source,
            licence=record.licence,
        ),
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
