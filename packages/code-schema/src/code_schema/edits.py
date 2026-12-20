"""Edits to a node as pure functions (M4.4 spec, M4W.3): `Node` in, `Node` out, no Django.

A draft's save applies one of these to the node its latest revision holds, writes the files and
reads them back with `parse_node_files`, so an edit only has to make the change; the format's rules
are checked by the same parse CI runs. M5's assistant calls the same functions (W5.2).

What an edit refuses itself — a block position out of range, a `try` block without its question,
an exam question that is not there — raises `EditError` with a sentence, since no file could say it.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any

from code_figures import COMPONENTS
from code_schema.answers import FigureAnswer
from code_schema.blocks import (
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
from code_schema.provenance import tracked
from code_schema.questions import TryQuestion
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


@tracked
def set_fields(
    node: Node,
    *,
    title: str | None = None,
    claim: str | None = None,
    region: str | None = None,
    level: Level | None = None,
    minutes: int | None = None,
) -> Node:
    """The given fields changed, the rest kept."""
    return replace(
        node,
        title=node.title if title is None else title,
        claim=node.claim if claim is None else claim,
        region=node.region if region is None else region,
        level=node.level if level is None else level,
        minutes=node.minutes if minutes is None else minutes,
    )


@tracked
def set_links(node: Node, kind: LinkKind, links: Sequence[Link]) -> Node:
    """One kind of link replaced whole: the lists are short, and CS0111 reads across kinds."""
    field: dict[str, Any] = {kind.replace("-", "_"): tuple(links)}
    return replace(node, **field)


@tracked
def set_resources(node: Node, resources: Sequence[Resource]) -> Node:
    return replace(node, resources=tuple(resources))


@tracked
def set_image_record(node: Node, record: ImageRecord) -> Node:
    """An image's record added, or replaced where its file is already recorded (M6IM.1)."""
    kept = [each for each in node.images if each.file != record.file]
    at = next((i for i, each in enumerate(node.images) if each.file == record.file), len(kept))
    kept.insert(at, record)
    return replace(node, images=tuple(kept))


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


@tracked
def remove_image(node: Node, file: str) -> Node:
    """An image gone whole: its record and every block that places it, on the page and in each
    exam stem (M6IM.3, #356)."""

    def kept(blocks: Sequence[Block]) -> list[Block]:
        return [b for b in blocks if not (isinstance(b, ImageBlock) and b.file == file)]

    exam = _stems_without(node, kept, f"the image {file}")
    images = tuple(each for each in node.images if each.file != file)
    return replace(
        _with_blocks(node, kept(node.blocks), list(node.questions)), images=images, exam=exam
    )


def _figure_file(stem: str) -> str:
    return f"{FIGURE_FOLDER}/{file_name(stem)}"


@tracked
def add_figure(
    node: Node,
    at: int | None,
    component: str | None = None,
    *,
    caption: str,
    alt: str | None = None,
    text: str | None = None,
    question: str | None = None,
) -> Node:
    """A new figure and its block at `at`: the file's whole text (the composer, M6CO.2), or a
    component's starter data with its alt text. Its stem is free, after its component.

    Made for a `question` instead (M6.6b spec, M6FA.7), it is placed by no block: it answers that
    question, as a try's figure or as the one figure in an exam question's stem."""
    by_text = text is not None and component is None and alt is None
    if not by_text and (text is not None or component is None or alt is None):
        raise EditError("give the file's text, or a component and alt text")
    if text is None:
        assert component is not None and alt is not None
        found = COMPONENTS.get(component)
        if found is None:
            raise EditError(f"{component} is not a component ({', '.join(sorted(COMPONENTS))})")
        text = starter_text(component, alt, found.starter)
    else:
        read, problems = read_figure("figure", text, file=_figure_file("figure"))
        if read is None:
            raise EditError("the new figure would not validate", problems)
        component = read.component
    taken = {f"{figure.stem}.yaml" for figure in node.figures}
    stem = free_name(f"{component}.yaml", taken).removesuffix(".yaml")
    figure, problems = read_figure(stem, text, file=_figure_file(stem))
    if figure is None:
        raise EditError("the new figure would not validate", problems)
    block = FigureBlock(stem, caption if caption.endswith("\n") else f"{caption}\n")
    # In file-name order, as figures/ is read, so the edit reads back as itself.
    figures = tuple(sorted((*node.figures, figure), key=lambda each: each.name))
    if question is not None:
        return _answered_by(replace(node, figures=figures), question, stem, caption)
    if at is None:
        raise EditError("a new figure goes at a place in the body, or with a question")
    return insert_block(replace(node, figures=figures), at, block)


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


@tracked
def set_figure(node: Node, stem: str, text: str) -> Node:
    """A figure's file replaced by `text`, kept as written; refused unless it validates."""
    if not any(figure.stem == stem for figure in node.figures):
        raise EditError(f"this draft has no figure {stem}")
    figure, problems = read_figure(stem, text, file=_figure_file(stem))
    if figure is None:
        raise EditError(f"the figure {stem} would not validate", problems)
    figures = tuple(figure if each.stem == stem else each for each in node.figures)
    return replace(node, figures=figures)


@tracked
def remove_figure(node: Node, stem: str) -> Node:
    """A figure gone whole: its file, every block that places it on the page and in each exam
    stem, and every try question's `figure` naming it (M6FG.5; #356's lesson)."""

    def kept(blocks: Sequence[Block]) -> list[Block]:
        return [b for b in blocks if not (isinstance(b, FigureBlock) and b.file == stem)]

    exam = _stems_without(node, kept, f"the figure {stem}")
    questions = [replace(q, figure=None) if q.figure == stem else q for q in node.questions]
    figures = tuple(each for each in node.figures if each.stem != stem)
    return replace(_with_blocks(node, kept(node.blocks), questions), figures=figures, exam=exam)


def placed_figures(node: Node) -> set[str]:
    """The stems a node places (M6FG.1, M6FA.3): its folder's read uses the same rule."""
    return placements(node.blocks, node.questions, node.exam)


@tracked
def without_unplaced_figures(node: Node) -> Node:
    """A figure goes with its last placement: an edit that removes it, a block or an exam
    question deleted, leaves no file nothing places (CS1021). A draft's save applies this after
    every edit, so no edit has to remember it."""
    placed = placed_figures(node)
    kept = tuple(figure for figure in node.figures if figure.stem in placed)
    return node if kept == node.figures else replace(node, figures=kept)


@tracked
def set_problem(node: Node, text: str) -> Node:
    """The node's problem replaced by `text`, kept as written; its block added at the body's end
    when it has none. Refused unless the file validates against this node's callouts."""
    problem, problems = read_problem(text, file=PROBLEM_FILE, misconceptions=node.misconceptions)
    if problem is None:
        raise EditError("the problem would not validate", problems)
    placed = any(isinstance(block, ProblemBlock) for block in node.blocks)
    with_problem = replace(node, problem=problem)
    return with_problem if placed else insert_block(with_problem, len(node.blocks), ProblemBlock())


@tracked
def remove_problem(node: Node) -> Node:
    """The node's problem gone whole: its file and its block."""
    if node.problem is None:
        raise EditError("this node has no problem")
    blocks = [block for block in node.blocks if not isinstance(block, ProblemBlock)]
    return replace(_with_blocks(node, blocks, list(node.questions)), problem=None)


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
    """A text, callout or sequence block ends its last line, in the body's line endings (#173):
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


def _asked(question: TryQuestion) -> TryQuestion:
    """A figure question is answered by the figure it shows (M6FA.3)."""
    if not isinstance(question.answer, FigureAnswer) or question.answer.figure == question.figure:
        return question
    if question.figure is None:
        raise EditError("a figure question needs the figure it is answered by")
    return replace(question, answer=FigureAnswer(figure=question.figure))


def _tested(question: ExamQuestion) -> ExamQuestion:
    """Its stem as it will be read back; a figure question is answered by the one figure there."""
    stem = faithful(question.stem, file="exam.yaml")
    if not isinstance(question.answer, FigureAnswer):
        return replace(question, stem=stem)
    placed = [figure for block in stem for figure in block.figures]
    if len(placed) != 1:
        raise EditError("a figure question needs the figure it is answered by")
    if question.answer.figure == placed[0]:
        return replace(question, stem=stem)
    return replace(question, stem=stem, answer=FigureAnswer(figure=placed[0]))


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


@tracked
def insert_block(node: Node, at: int, block: Block, question: TryQuestion | None = None) -> Node:
    """`block` at position `at`; a `try` block brings its question in with it."""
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


@tracked
def delete_block(node: Node, at: int) -> Node:
    """The block at `at` removed; a `try` block takes its question with it. The problem's block
    goes only with its problem (`remove_problem`), never alone (M6PR.6)."""
    _check_position(node, at)
    if isinstance(node.blocks[at], ProblemBlock):
        raise EditError("the problem's block goes with the problem: remove the problem instead")
    blocks = list(node.blocks)
    removed = blocks.pop(at)
    questions = list(node.questions)
    if isinstance(removed, TryBlock):
        questions.pop(_place_of(questions, removed.question))
    return _with_blocks(node, blocks, questions)


@tracked
def update_block(node: Node, at: int, block: Block, question: TryQuestion | None = None) -> Node:
    """The block at `at` replaced in place. A `try` block's question is edited through it: a try
    replacing a try replaces its question where it is listed; a try replacing another block brings
    its question in; another block replacing a try takes the old question out."""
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


@tracked
def move_block(node: Node, at: int, to: int) -> Node:
    """The block at `at` moved to position `to`. The questions list stays as it is: node.yaml's
    order is the author's, and the body's markers say where each is asked (#173)."""
    _check_position(node, at)
    _check_position(node, to)
    blocks = list(node.blocks)
    blocks.insert(to, blocks.pop(at))
    return _with_blocks(node, blocks, node.questions)


def _exam_index(node: Node, question_id: str) -> int:
    for index, question in enumerate(node.exam):
        if question.id == question_id:
            return index
    raise EditError(f"the exam pool has no question {question_id}")


@tracked
def add_exam_question(node: Node, question: ExamQuestion) -> Node:
    if any(asked.id == question.id for asked in node.exam):
        raise EditError(f"{question.id} is already in the exam pool")
    return replace(node, exam=(*node.exam, _tested(question)))


@tracked
def update_exam_question(node: Node, question_id: str, question: ExamQuestion) -> Node:
    index = _exam_index(node, question_id)
    exam = list(node.exam)
    exam[index] = _tested(question)
    return replace(node, exam=tuple(exam))


@tracked
def delete_exam_question(node: Node, question_id: str) -> Node:
    index = _exam_index(node, question_id)
    return replace(node, exam=node.exam[:index] + node.exam[index + 1 :])
