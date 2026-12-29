"""Edits to a node as commands (part 7 spec, E3): `Node` in, `Node` out, no Django.

An edit is a class: what it changes (`apply`), the change line its revision keeps (`describe`) and,
for one that moves blocks, how a draft's AI origins follow them (`relabel`). `run` is the one path:
apply, drop the figures nothing places, carry the origins. The API reads an edit as its JSON, by
`kind`, so the class is also the request (E4).

A draft's save runs one of these on the node its latest revision holds, writes the files and reads
them back with `parse_node_files`, so an edit only has to make the change; the format's rules are
checked by the same parse CI runs. What an edit refuses itself — a block position out of range, a
`try` block without its question, an exam question that is not there — raises `EditError` with a
sentence, since no file could say it.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import reduce
from operator import or_
from typing import TYPE_CHECKING, Any, ClassVar, Literal

from code_figures import FigureKit
from code_schema.answers import FigureAnswer, NeedsItsFigure
from code_schema.blocks import (
    AnyBlock,
    Block,
    FigureBlock,
    ImageBlock,
    ProblemBlock,
    TextBlock,
    TryBlock,
)
from code_schema.body import parse_blocks, write_blocks
from code_schema.exam import ExamQuestion
from code_schema.figure_answers import placements
from code_schema.figures import file_name, read_figure, starter_text
from code_schema.files import FIGURE_FOLDER, PROBLEM_FILE
from code_schema.images import ImageRecord, free_name
from code_schema.levels import Level
from code_schema.links import Link
from code_schema.math import FORMULA_CODES
from code_schema.node import Node
from code_schema.problem_file import read_problem
from code_schema.problems import Problem
from code_schema.provenance import Labels, Receipt, attach, carry_origins, labels_of
from code_schema.questions import TryQuestion
from code_schema.refs import ExamRef, FigureRef, ItemRef
from code_schema.resources import Resource
from code_schema.vocabulary import LinkKind


class EditError(ValueError):
    """An edit that cannot apply to this node: its message is a sentence for the editor, with the
    problems of a figure's or a problem's file that would not validate (M6FG.5, M6PR.6)."""

    def __init__(self, message: str, problems: Sequence[Problem] = ()) -> None:
        super().__init__(message)
        self.problems = list(problems)


class Unfaithful(EditError):
    """The blocks would not read back as sent: a title with a newline, a ::: line inside a
    block's text. Storing them would store something else than the edit (#174)."""


def _stems_without(
    node: Node, kept: Callable[[Sequence[Block]], list[Block]], what: str
) -> tuple[ExamQuestion, ...]:
    """Each exam stem with `kept`'s blocks only. A stem it would leave empty is refused, naming its
    question, since an empty stem does not read (CS0816): the author edits it first (#377)."""
    emptied = [q.id for q in node.exam if q.stem and not write_blocks(kept(q.stem)).strip()]
    if emptied:
        named = ", ".join(emptied)
        whose = "question" if len(emptied) == 1 else "questions"
        raise EditError(
            f"{what} is the whole stem of the exam {whose} {named}: edit or delete it first"
        )
    return tuple(
        q if kept(q.stem) == list(q.stem) else replace(q, stem=faithful(kept(q.stem)))
        for q in node.exam
    )


def _figure_file(stem: str) -> str:
    return f"{FIGURE_FOLDER}/{file_name(stem)}"


ASKED_CAPTION = "The figure the question is answered by."


def _answered_by(node: Node, question_id: str, stem: str, caption: str) -> Node:
    """`question_id` answered by the figure `stem` (M6FA.3): a try names it as its figure; an exam
    question's stem places it as its one figure, after whatever else the stem says."""
    answer = FigureAnswer(figure=stem)
    for question in node.questions:
        if question.id == question_id:
            changed = replace(question, figure=stem, answer=answer)
            return replace(
                node,
                questions=tuple(changed if q is question else q for q in node.questions),
            )
    for asked in node.exam:
        if asked.id == question_id:
            # The figure it was answered by goes; any other is the author's, and a figure
            # question's stem places one figure (CS0824): they remove it, rather than lose it
            # without a word (#414).
            tasked = {f.stem for f in node.figures if f.interact is not None and f.stem != stem}
            if any(isinstance(b, FigureBlock) and b.file not in tasked for b in asked.stem):
                raise EditError(
                    f"the stem of {question_id} already places a figure: remove it first, "
                    "a figure question is answered by its stem's one figure"
                )
            kept = [b for b in asked.stem if not isinstance(b, FigureBlock)]
            said = (caption or ASKED_CAPTION).rstrip("\n") + "\n"
            shown = faithful([*kept, FigureBlock(stem, said)], file="exam.yaml")
            changed_exam = replace(asked, stem=shown, answer=answer)
            return replace(node, exam=tuple(changed_exam if q is asked else q for q in node.exam))
    raise EditError(f"this node has no question {question_id}")


def placed_figures(node: Node) -> set[str]:
    """The stems a node places (M6FG.1, M6FA.3): its folder's read uses the same rule."""
    return placements(node.blocks, node.questions, node.exam)


def _merged(blocks: Sequence[Block]) -> list[Block]:
    """Adjacent text blocks joined: the body reads them back as one, so they are stored as one,
    with a blank line between them so the two stay paragraphs (#258)."""
    out: list[Block] = []
    for block in blocks:
        last = out[-1] if out else None
        if isinstance(block, TextBlock) and isinstance(last, TextBlock):
            out[-1] = TextBlock(markdown=last.markdown + _gap(last.markdown) + block.markdown)
        else:
            out.append(block)
    return out


def _gap(markdown: str) -> str:
    """What a text needs after it for a paragraph to follow: a blank line, in its line endings."""
    if markdown.endswith(("\n\n", "\r\n\r\n")):
        return ""
    return "\r\n" if markdown.endswith("\r\n") else "\n"


def _check_position(node: Node, at: int, *, inserting: bool = False) -> None:
    last = len(node.blocks) if inserting else len(node.blocks) - 1
    if not 0 <= at <= last:
        raise EditError(f"there is no block position {at} (0 to {last})")


def _check_lines(node: Node, block: Block) -> None:
    """A block that holds its own text (every kind but a try or a problem, which only place one)
    ends its last line, in the body's line endings (#173):
    otherwise its prose runs into the next block, or the body would not read back as its blocks."""
    if isinstance(block, TryBlock | ProblemBlock):
        return
    crlf = "\r\n" in node.body
    text = block.text
    if not text.endswith("\n"):
        raise EditError("a block's text ends with a newline")
    if ("\r\n" in text) != crlf or (crlf and "\n" in text.replace("\r\n", "")):
        ending = "\\r\\n" if crlf else "\\n"
        raise EditError(f"a block's text uses the body's line endings ({ending})")


def _asked_before(blocks: Sequence[Block], at: int) -> int:
    """How many questions are asked before position `at`: where a new one goes in the list."""
    return sum(isinstance(block, TryBlock) for block in blocks[:at])


def faithful(blocks: Sequence[Block], *, file: str = "body.md") -> tuple[Block, ...]:
    """The blocks as they will be read back, adjacent texts joined as paragraphs; refused when
    they would read back as anything else: a body, or an exam question's stem (M4P.3; #268)."""
    intended = _merged(blocks)
    text = write_blocks(intended)
    read, _, problems = parse_blocks(text, file=file)
    # A formula's own problems say what it holds, not how it is written: the save's check
    # refuses them by their codes (M6MX.3).
    if any(p.code not in FORMULA_CODES for p in problems) or list(read) != intended:
        raise Unfaithful(
            "the blocks would read back as something else: keep a title on one line, and ::: "
            "lines out of a block's text"
        )
    return read


def _with_blocks(node: Node, blocks: Sequence[Block], questions: Sequence[TryQuestion]) -> Node:
    """The node with these blocks as its body, only if the body reads back as exactly them."""
    return replace(node, blocks=faithful(blocks), questions=tuple(questions))


def _placed[Q: (TryQuestion, ExamQuestion)](question: Q, figures: Sequence[str]) -> Q:
    """Its answer as the figures it shows place it (`Answer.placed`), for an edit."""
    try:
        answer = question.answer.placed(figures)
    except NeedsItsFigure as error:
        raise EditError("a figure question needs the figure it is answered by") from error
    return question if answer is question.answer else replace(question, answer=answer)


def _asked(question: TryQuestion) -> TryQuestion:
    """A try question as the figure it shows places its answer (M6FA.3)."""
    return _placed(question, [] if question.figure is None else [question.figure])


def _tested(question: ExamQuestion) -> ExamQuestion:
    """Its stem as it will be read back, its answer as the figures there place it."""
    stem = faithful(question.stem, file="exam.yaml")
    return _placed(replace(question, stem=stem), [f for block in stem for f in block.figures])


def _question_for(
    block: Block, question: TryQuestion | None, questions: Sequence[TryQuestion]
) -> None:
    """A `try` block must bring its question, under the id it names, and the id must be new; any
    other block brings none (#174)."""
    if not isinstance(block, TryBlock):
        if question is not None:
            raise EditError(
                f"a question goes with a try block, not a {type(block).__name__.lower()}"
            )
        return
    if question is None or question.id != block.question:
        raise EditError(f"a try block for {block.question} needs its question, with that id")
    if any(asked.id == question.id for asked in questions):
        raise EditError(f"{question.id} is already asked in this node")


def _place_of(questions: Sequence[TryQuestion], question_id: str) -> int:
    """Where the question asked by a `try` block is listed: found by id, since node.yaml may list
    questions in another order than the body asks them (#173)."""
    for place, question in enumerate(questions):
        if question.id == question_id:
            return place
    raise EditError(f"the node has no question {question_id}")


def _exam_index(node: Node, question_id: str) -> int:
    for index, question in enumerate(node.exam):
        if question.id == question_id:
            return index
    raise EditError(f"the exam pool has no question {question_id}")


def without_unplaced_figures(node: Node) -> Node:
    """A figure goes with its last placement: an edit that removes it, a block or an exam
    question deleted, leaves no file nothing places (CS1021). `Edit.run` applies this after every
    edit, so no edit has to remember it."""
    placed = placed_figures(node)
    kept = tuple(figure for figure in node.figures if figure.stem in placed)
    return node if kept == node.figures else replace(node, figures=kept)


@dataclass(frozen=True, kw_only=True)
class Edit(ABC):
    """One change to a node. A kind is a subclass with its `kind`, registered as it is defined."""

    KINDS: ClassVar[dict[str, type[Edit]]] = {}
    kind: str

    def __init_subclass__(cls, sent: bool = True, **rest: Any) -> None:
        super().__init_subclass__(**rest)
        if sent and (kind := cls.__dict__.get("kind")) is not None:
            Edit.KINDS[kind if isinstance(kind, str) else kind.default] = cls

    @abstractmethod
    def apply(self, node: Node) -> Node:
        """The node with the change made, or an EditError saying why it cannot be."""

    @abstractmethod
    def describe(self) -> str:
        """The change line its revision keeps: "deleted block 3"."""

    def relabel(self, labels: Labels, before: Node, after: Node) -> Labels:
        """`before`'s blocks with their refs, as this edit leaves them: moved, a new one with none,
        a removed one gone. Most edits move no block."""
        return labels

    def renamed(self) -> Mapping[ItemRef, ItemRef]:
        """An item it gives a new ref, by its new ref: an exam question whose id changed."""
        return {}

    def run(self, node: Node) -> Node:
        """The one path every edit takes; no kind a client sends overrides it."""
        after = without_unplaced_figures(self.apply(node))
        if node.provenance is None:
            return after
        labels = self.relabel(labels_of(node), node, after)
        return carry_origins(node, after, labels, self.renamed())


@dataclass(frozen=True, kw_only=True)
class SetFields(Edit):
    """The given fields changed, the rest kept."""

    kind: Literal["set-fields"] = "set-fields"
    title: str | None = None
    claim: str | None = None
    region: str | None = None
    level: Level | None = None
    minutes: int | None = None

    def _given(self) -> list[str]:
        names = ("title", "claim", "region", "level", "minutes")
        return [name for name in names if getattr(self, name) is not None]

    def apply(self, node: Node) -> Node:
        return replace(node, **{name: getattr(self, name) for name in self._given()})

    def describe(self) -> str:
        return f"set {', '.join(self._given()) or 'nothing'}"


@dataclass(frozen=True, kw_only=True)
class SetLinks(Edit):
    """One kind of link replaced whole: the lists are short, and CS0111 reads across kinds."""

    kind: Literal["set-links"] = "set-links"
    link_kind: LinkKind
    links: tuple[Link, ...]

    def apply(self, node: Node) -> Node:
        changed: dict[str, Any] = {self.link_kind.replace("-", "_"): tuple(self.links)}
        return replace(node, **changed)

    def describe(self) -> str:
        return f"replaced the {self.link_kind} links"


@dataclass(frozen=True, kw_only=True)
class SetResources(Edit):
    kind: Literal["set-resources"] = "set-resources"
    resources: tuple[Resource, ...]

    def apply(self, node: Node) -> Node:
        return replace(node, resources=tuple(self.resources))

    def describe(self) -> str:
        return "replaced the resources"


@dataclass(frozen=True, kw_only=True)
class SetImageRecord(Edit):
    """An image's record added, or replaced where its file is already recorded (M6IM.1)."""

    kind: Literal["set-image-record"] = "set-image-record"
    record: ImageRecord

    def apply(self, node: Node) -> Node:
        record = self.record
        kept = [each for each in node.images if each.file != record.file]
        at = next((i for i, each in enumerate(node.images) if each.file == record.file), len(kept))
        kept.insert(at, record)
        return replace(node, images=tuple(kept))

    def describe(self) -> str:
        return f"edited the image {self.record.file}"


def _without(labels: Labels, gone: Callable[[Block], bool]) -> Labels:
    return [(block, held) for block, held in labels if not gone(block)]


@dataclass(frozen=True, kw_only=True)
class RemoveImage(Edit):
    """An image gone whole: its record and every block that places it, on the page and in each
    exam stem (M6IM.3, #356). Its file goes with its record, in the save."""

    kind: Literal["remove-image"] = "remove-image"
    file: str

    def _places(self, block: Block) -> bool:
        return isinstance(block, ImageBlock) and block.file == self.file

    def apply(self, node: Node) -> Node:
        if not any(each.file == self.file for each in node.images):
            raise EditError(f"this draft has no image {self.file}")

        def kept(blocks: Sequence[Block]) -> list[Block]:
            return [b for b in blocks if not self._places(b)]

        exam = _stems_without(node, kept, f"the image {self.file}")
        images = tuple(each for each in node.images if each.file != self.file)
        return replace(
            _with_blocks(node, kept(node.blocks), list(node.questions)), images=images, exam=exam
        )

    def relabel(self, labels: Labels, before: Node, after: Node) -> Labels:
        return _without(labels, self._places)

    def describe(self) -> str:
        return f"removed the image {self.file}"


@dataclass(frozen=True, kw_only=True)
class AddFigure(Edit):
    """A new figure and its block at `at`: the file's whole text (the composer, M6CO.2), or a
    component's starter data with its alt text. Its stem is free, after its component.

    Made for a `question` instead (M6.6b spec, M6FA.7), it is placed by no block: it answers that
    question, as a try's figure or as the one figure in an exam question's stem."""

    kind: Literal["add-figure"] = "add-figure"
    at: int | None = None
    question: str | None = None
    caption: str = ""
    component: str | None = None
    alt: str | None = None
    text: str | None = None

    def apply(self, node: Node) -> Node:
        component, alt, text = self.component, self.alt, self.text
        by_text = text is not None and component is None and alt is None
        if not by_text and (text is not None or component is None or alt is None):
            raise EditError("give the file's text, or a component and alt text")
        if text is None:
            assert component is not None and alt is not None
            found = FigureKit.KITS.get(component)
            if found is None:
                raise EditError(
                    f"{component} is not a component ({', '.join(sorted(FigureKit.KITS))})"
                )
            text = starter_text(component, alt, found.starter)
        # Read once (the second audit: it was read twice). Its name comes from its component:
        # given, the name is known first and the read names its own file; pasted, only reading it
        # tells, and the name changes nothing the read found.
        taken = {f"{each.stem}.yaml" for each in node.figures}

        def named(kind: str) -> str:
            return free_name(f"{kind}.yaml", taken).removesuffix(".yaml")

        first = "figure" if component is None else named(component)
        figure, problems = read_figure(first, text, file=_figure_file(first))
        if figure is None:
            raise EditError("the new figure would not validate", problems)
        if component is None:
            figure = replace(figure, stem=named(figure.component))
        stem = figure.stem
        caption = self.caption
        block = FigureBlock(stem, caption if caption.endswith("\n") else f"{caption}\n")
        # In file-name order, as figures/ is read, so the edit reads back as itself.
        figures = tuple(sorted((*node.figures, figure), key=lambda each: each.name))
        if self.question is not None:
            return _answered_by(replace(node, figures=figures), self.question, stem, caption)
        if self.at is None:
            raise EditError("a new figure goes at a place in the body, or with a question")
        return InsertBlock(at=self.at, block=block).apply(replace(node, figures=figures))

    def relabel(self, labels: Labels, before: Node, after: Node) -> Labels:
        if self.question is not None or self.at is None:
            return labels
        return [*labels[: self.at], (after.blocks[self.at], []), *labels[self.at :]]

    def describe(self) -> str:
        return f"added a {self.component} figure" if self.component else "added a figure"


@dataclass(frozen=True, kw_only=True)
class SetFigure(Edit):
    """A figure's file replaced by `text`, kept as written; refused unless it validates."""

    kind: Literal["set-figure"] = "set-figure"
    stem: str
    text: str

    def apply(self, node: Node) -> Node:
        stem = self.stem
        if not any(figure.stem == stem for figure in node.figures):
            raise EditError(f"this draft has no figure {stem}")
        figure, problems = read_figure(stem, self.text, file=_figure_file(stem))
        if figure is None:
            raise EditError(f"the figure {stem} would not validate", problems)
        figures = tuple(figure if each.stem == stem else each for each in node.figures)
        return replace(node, figures=figures)

    def describe(self) -> str:
        return f"changed the figure {self.stem}"


@dataclass(frozen=True, kw_only=True)
class RemoveFigure(Edit):
    """A figure gone whole: its file, every block that places it on the page and in each exam
    stem, and every try question's `figure` naming it (M6FG.5; #356's lesson)."""

    kind: Literal["remove-figure"] = "remove-figure"
    stem: str

    def _places(self, block: Block) -> bool:
        return isinstance(block, FigureBlock) and block.file == self.stem

    def apply(self, node: Node) -> Node:
        stem = self.stem

        def kept(blocks: Sequence[Block]) -> list[Block]:
            return [b for b in blocks if not self._places(b)]

        exam = _stems_without(node, kept, f"the figure {stem}")
        questions = [replace(q, figure=None) if q.figure == stem else q for q in node.questions]
        figures = tuple(each for each in node.figures if each.stem != stem)
        return replace(_with_blocks(node, kept(node.blocks), questions), figures=figures, exam=exam)

    def relabel(self, labels: Labels, before: Node, after: Node) -> Labels:
        return _without(labels, self._places)

    def describe(self) -> str:
        return f"removed the figure {self.stem}"


@dataclass(frozen=True, kw_only=True)
class SetProblem(Edit):
    """The node's problem replaced by `text`, kept as written; its block added at the body's end
    when it has none. Refused unless the file validates against this node's callouts."""

    kind: Literal["set-problem"] = "set-problem"
    text: str

    def apply(self, node: Node) -> Node:
        problem, problems = read_problem(
            self.text, file=PROBLEM_FILE, misconceptions=node.misconceptions
        )
        if problem is None:
            raise EditError("the problem would not validate", problems)
        placed = any(isinstance(block, ProblemBlock) for block in node.blocks)
        with_problem = replace(node, problem=problem)
        if placed:
            return with_problem
        return InsertBlock(at=len(node.blocks), block=ProblemBlock()).apply(with_problem)

    def relabel(self, labels: Labels, before: Node, after: Node) -> Labels:
        if any(isinstance(block, ProblemBlock) for block in before.blocks):
            return labels
        return [*labels, (after.blocks[-1], [])]

    def describe(self) -> str:
        return "set the problem"


@dataclass(frozen=True, kw_only=True)
class RemoveProblem(Edit):
    """The node's problem gone whole: its file and its block."""

    kind: Literal["remove-problem"] = "remove-problem"

    def apply(self, node: Node) -> Node:
        if node.problem is None:
            raise EditError("this node has no problem")
        blocks = [block for block in node.blocks if not isinstance(block, ProblemBlock)]
        return replace(_with_blocks(node, blocks, list(node.questions)), problem=None)

    def relabel(self, labels: Labels, before: Node, after: Node) -> Labels:
        return _without(labels, lambda block: isinstance(block, ProblemBlock))

    def describe(self) -> str:
        return "removed the problem"


@dataclass(frozen=True, kw_only=True)
class InsertBlock(Edit):
    """`block` at position `at`; a `try` block brings its question in with it."""

    kind: Literal["insert-block"] = "insert-block"
    at: int
    block: AnyBlock
    question: TryQuestion | None = None

    def apply(self, node: Node) -> Node:
        at, block, question = self.at, self.block, self.question
        _check_position(node, at, inserting=True)
        _check_lines(node, block)
        blocks = list(node.blocks)
        questions = list(node.questions)
        _question_for(block, question, questions)
        if isinstance(block, TryBlock):
            assert question is not None
            questions.insert(min(_asked_before(blocks, at), len(questions)), _asked(question))
        blocks.insert(at, block)
        return _with_blocks(node, blocks, questions)

    def relabel(self, labels: Labels, before: Node, after: Node) -> Labels:
        return [*labels[: self.at], (self.block, []), *labels[self.at :]]

    def describe(self) -> str:
        return f"inserted a {self.block.kind} block at {self.at}"


@dataclass(frozen=True, kw_only=True)
class AddImage(Edit):
    """An image's record and its block at `at`, one save (M6IM.4); its file comes with the save."""

    kind: Literal["add-image"] = "add-image"
    at: int
    record: ImageRecord
    caption: str

    def _block(self) -> ImageBlock:
        caption = self.caption if self.caption.endswith("\n") else f"{self.caption}\n"
        return ImageBlock(file=self.record.file, caption=caption)

    def apply(self, node: Node) -> Node:
        recorded = SetImageRecord(record=self.record).apply(node)
        return InsertBlock(at=self.at, block=self._block()).apply(recorded)

    def relabel(self, labels: Labels, before: Node, after: Node) -> Labels:
        return [*labels[: self.at], (self._block(), []), *labels[self.at :]]

    def describe(self) -> str:
        return f"added the image {self.record.file}"


@dataclass(frozen=True, kw_only=True)
class DeleteBlock(Edit):
    """The block at `at` removed; a `try` block takes its question with it. The problem's block
    goes only with its problem (`RemoveProblem`), never alone (M6PR.6)."""

    kind: Literal["delete-block"] = "delete-block"
    at: int

    def apply(self, node: Node) -> Node:
        at = self.at
        _check_position(node, at)
        if isinstance(node.blocks[at], ProblemBlock):
            raise EditError("the problem's block goes with the problem: remove the problem instead")
        blocks = list(node.blocks)
        removed = blocks.pop(at)
        questions = list(node.questions)
        if isinstance(removed, TryBlock):
            questions.pop(_place_of(questions, removed.question))
        return _with_blocks(node, blocks, questions)

    def relabel(self, labels: Labels, before: Node, after: Node) -> Labels:
        return [*labels[: self.at], *labels[self.at + 1 :]]

    def describe(self) -> str:
        return f"deleted block {self.at}"


@dataclass(frozen=True, kw_only=True)
class UpdateBlock(Edit):
    """The block at `at` replaced in place. A `try` block's question is edited through it: a try
    replacing a try replaces its question where it is listed; a try replacing another block brings
    its question in; another block replacing a try takes the old question out."""

    kind: Literal["update-block"] = "update-block"
    at: int
    block: AnyBlock
    question: TryQuestion | None = None

    def apply(self, node: Node) -> Node:
        at, block, question = self.at, self.block, self.question
        _check_position(node, at)
        _check_lines(node, block)
        old = node.blocks[at]
        blocks = list(node.blocks)
        blocks[at] = block
        questions = list(node.questions)
        place = min(_asked_before(node.blocks, at), len(questions))
        if isinstance(old, TryBlock):
            place = _place_of(questions, old.question)
            questions.pop(place)
        _question_for(block, question, questions)
        if isinstance(block, TryBlock):
            assert question is not None
            questions.insert(place, _asked(question))
        return _with_blocks(node, blocks, questions)

    def relabel(self, labels: Labels, before: Node, after: Node) -> Labels:
        changed = list(labels)
        changed[self.at] = (self.block, labels[self.at][1])
        return changed

    def describe(self) -> str:
        return f"updated block {self.at}"


@dataclass(frozen=True, kw_only=True)
class MoveBlock(Edit):
    """The block at `at` moved to position `to`. The questions list stays as it is: node.yaml's
    order is the author's, and the body's markers say where each is asked (#173)."""

    kind: Literal["move-block"] = "move-block"
    at: int
    to: int

    def apply(self, node: Node) -> Node:
        _check_position(node, self.at)
        _check_position(node, self.to)
        blocks = list(node.blocks)
        blocks.insert(self.to, blocks.pop(self.at))
        return _with_blocks(node, blocks, node.questions)

    def relabel(self, labels: Labels, before: Node, after: Node) -> Labels:
        moved = list(labels)
        moved.insert(self.to, moved.pop(self.at))
        return moved

    def describe(self) -> str:
        return f"moved block {self.at} to {self.to}"


@dataclass(frozen=True, kw_only=True)
class AddExamQuestion(Edit):
    kind: Literal["add-exam-question"] = "add-exam-question"
    question: ExamQuestion

    def apply(self, node: Node) -> Node:
        if any(asked.id == self.question.id for asked in node.exam):
            raise EditError(f"{self.question.id} is already in the exam pool")
        return replace(node, exam=(*node.exam, _tested(self.question)))

    def describe(self) -> str:
        return f"added exam question {self.question.id}"


@dataclass(frozen=True, kw_only=True)
class UpdateExamQuestion(Edit):
    kind: Literal["update-exam-question"] = "update-exam-question"
    question_id: str
    question: ExamQuestion

    def apply(self, node: Node) -> Node:
        index = _exam_index(node, self.question_id)
        exam = list(node.exam)
        exam[index] = _tested(self.question)
        return replace(node, exam=tuple(exam))

    def renamed(self) -> Mapping[ItemRef, ItemRef]:
        return {ExamRef(self.question.id): ExamRef(self.question_id)}

    def describe(self) -> str:
        return f"updated exam question {self.question_id}"


@dataclass(frozen=True, kw_only=True)
class DeleteExamQuestion(Edit):
    kind: Literal["delete-exam-question"] = "delete-exam-question"
    question_id: str

    def apply(self, node: Node) -> Node:
        index = _exam_index(node, self.question_id)
        return replace(node, exam=node.exam[:index] + node.exam[index + 1 :])

    def describe(self) -> str:
        return f"deleted exam question {self.question_id}"


# The kinds as one type, for a schema that says which there are: read from the classes. To a type
# checker it is an `Edit`.
if TYPE_CHECKING:
    AnyEdit = Edit
else:
    AnyEdit = reduce(or_, Edit.KINDS.values())


@dataclass(frozen=True)
class Accepted(Edit, sent=False):
    """An edit that keeps an AI proposal: it runs, then the proposal's public receipt is attached
    to `ref`, or, with no ref, to the one figure the edit added (a new figure's stem is free only
    once it is made). `component`, when given, is the component that figure must keep. Built by the
    server from a stored proposal, so it is not one of the kinds a request sends."""

    edit: Edit
    identity: str
    receipt: Receipt
    ref: ItemRef | None = None
    component: str | None = None
    kind: str = field(default="accepted", init=False)

    def apply(self, node: Node) -> Node:
        changed = self.edit.run(node)
        ref = self.ref
        if ref is None:
            old = {f.stem for f in node.figures}
            added = [f.stem for f in changed.figures if f.stem not in old]
            if len(added) != 1:
                raise EditError("Save must add exactly this figure.")
            ref = FigureRef(added[0])
        if self.component is not None:
            figure = ref.find(changed)
            if getattr(figure, "component", None) != self.component:
                raise EditError("The chosen figure component changed.")
        return attach(changed, ref, self.identity, self.receipt)

    def run(self, node: Node) -> Node:
        # The edit inside carried the origins; attaching binds the rest. Nothing moves twice.
        return self.apply(node)

    def bound(self, node: Node, after: Node) -> ItemRef:
        """The ref the receipt went to: what a score is saved against."""
        if self.ref is not None:
            return self.ref
        old = {f.stem for f in node.figures}
        return FigureRef(next(f.stem for f in after.figures if f.stem not in old))

    def describe(self) -> str:
        return f"kept AI proposal {self.identity}"
