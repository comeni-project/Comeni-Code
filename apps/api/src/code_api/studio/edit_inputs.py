"""Validated edit inputs shared by Studio's routes and drafting adapters."""

from collections.abc import Sequence
from typing import Any

from ninja import Schema

from code_api.content.schemas import BlockOut
from code_schema import (
    Answer,
    Block,
    ChoiceAnswer,
    ExamQuestion,
    FigureAnswer,
    Level,
    NumberAnswer,
    Option,
    OrderAnswer,
    SequenceAnswer,
    TryQuestion,
    Varied,
)
from code_schema.answers import AnswerKind
from code_schema.edits import EditError, write_faithfully
from code_schema.vocabulary import Display, ResourceKind


class LinkIn(Schema):
    node: str
    reason: str


class OptionIn(Schema):
    """An option's text, or a figure's stem (M6FA.3): one or the other."""

    text: str = ""
    figure: str | None = None
    right: bool = False
    misconception: str = ""
    plain: bool = False


class AnswerIn(Schema):
    """A question's answer, flat as the files write it (M4Q.3): `options` for a choice; `answer`,
    `unit` and `tolerance` for a number; `answer` as text, `accept` and `exact` for a sequence;
    `steps` for an order; nothing for a figure question, which its figure answers (M6FA.3)."""

    kind: AnswerKind
    options: list[OptionIn] | None = None
    answer: float | int | str | None = None
    unit: str = ""
    tolerance: float | int | None = None
    accept: list[str] = []
    exact: bool = False
    steps: list[str] | None = None


class TryQuestionIn(AnswerIn):
    id: str
    ask: str
    hints: list[str]
    rationale: str
    figure: str | None = None  # a figure's stem, drawn above the ask (M6FG.1)


class VariantsIn(Schema):
    """A question drawn from a seed: its kit, and the params it draws within (M8.6 spec, V1)."""

    kit: str
    params: dict[str, Any]


class ExamQuestionIn(AnswerIn):
    id: str
    title: str
    claim: str = ""
    stem: list[BlockOut]  # blocks, as on a page; code-schema writes the MyST (M4P.3)
    level: Level | None = None
    rationale: str
    variants: VariantsIn | None = None  # in place of the answer's fields


class ResourceIn(Schema):
    kind: ResourceKind
    provider: str
    url: str
    video: str = ""
    part: str = ""
    covers: str
    licence: str
    display: Display
    level: Level


class FieldsIn(Schema):
    revision: int
    title: str | None = None
    claim: str | None = None
    region: str | None = None
    level: Level | None = None
    minutes: int | None = None


class LinksIn(Schema):
    revision: int
    links: list[LinkIn]


class InsertBlockIn(Schema):
    revision: int
    at: int
    block: BlockOut
    question: TryQuestionIn | None = None


class UpdateBlockIn(Schema):
    revision: int
    block: BlockOut
    question: TryQuestionIn | None = None


class MoveBlockIn(Schema):
    revision: int
    to: int


class ResourcesIn(Schema):
    revision: int
    resources: list[ResourceIn]


class ExamIn(Schema):
    revision: int
    question: ExamQuestionIn


def _answer(given: AnswerIn, figure: str | None = None) -> Answer:
    """As written. Built inside the edit, so a missing answer is an EditError; other malformed
    answers — an order's count, repeated texts — are left for the parse to refuse in its words."""
    match given.kind:
        case "choice":
            return ChoiceAnswer(
                options=tuple(
                    Option(
                        text=o.text,
                        right=o.right,
                        misconception=o.misconception,
                        plain=o.plain,
                        figure=o.figure,
                    )
                    for o in given.options or []
                )
            )
        case "sequence":
            if not isinstance(given.answer, str):
                raise EditError("a sequence question needs its answer as text")
            return SequenceAnswer(value=given.answer, accept=tuple(given.accept), exact=given.exact)
        case "order":
            return OrderAnswer(steps=tuple(given.steps or ()))
        case "figure":
            if figure is None:
                raise EditError("a figure question needs the figure it is answered by")
            return FigureAnswer(figure=figure)
    if given.answer is None or isinstance(given.answer, str):
        raise EditError("a number question needs its answer")
    return NumberAnswer(value=given.answer, unit=given.unit, tolerance=given.tolerance)


def _try_question(given: TryQuestionIn | None) -> TryQuestion | None:
    if given is None:
        return None
    return TryQuestion(
        id=given.id,
        ask=given.ask,
        answer=_answer(given, given.figure),
        hints=tuple(given.hints),
        rationale=given.rationale,
        figure=given.figure or None,
    )


def _exam_question(given: ExamQuestionIn) -> ExamQuestion:
    return ExamQuestion(
        id=given.id,
        title=given.title,
        claim=given.claim,
        stem=write_faithfully(given.stem, file="exam.yaml"),
        answer=_answer(given, _stem_figure(given.stem))
        if given.variants is None
        else _varied(given, given.variants),
        level=given.level,
        rationale=given.rationale,
    )


def _varied(given: ExamQuestionIn, variants: VariantsIn) -> Varied:
    if given.answer is not None or given.options or given.steps:
        raise EditError("a question with variants has no answer: its kit gives the answer")
    return Varied(kind=given.kind, kit=variants.kit, params=variants.params)


def _stem_figure(stem: Sequence[Block]) -> str | None:
    """The figure an exam figure question is answered by: its stem's one figure (M6FA.3)."""
    placed = [figure for block in stem for figure in block.figures]
    return placed[0] if len(placed) == 1 else None
