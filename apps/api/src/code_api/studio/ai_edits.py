"""One captured target to one validated edit; model output never selects a tool or path.

A target is an `ItemRef`; each kind a model may draft has one `Drafting` here: what the model is
shown of the item, the class its reply is read as, and the edit that puts the reply in place. A kind
with none (the node, a resource) cannot be drafted whole.
"""

from abc import ABC, abstractmethod
from typing import Any, cast

import yaml

from code_api.codec import as_json, read
from code_api.studio.ai_refusals import InvalidEdit, WrongTarget, model_values
from code_schema import (
    Block,
    BlockRef,
    ExamQuestion,
    ExamRef,
    FigureRef,
    ItemRef,
    Node,
    ProblemRef,
    RefError,
    Resource,
    TryBlock,
    TryQuestion,
    TryRef,
    Varied,
)
from code_schema.edits import (
    Edit,
    SetFigure,
    SetProblem,
    SetResources,
    UpdateBlock,
    UpdateExamQuestion,
)
from code_schema.figures import FigureFile, read_figure
from code_schema.problem_file import ProblemFile


def checked[T](kind: type[T], value: dict[str, Any]) -> T:
    """A model's reply as one of the format's classes, holding nothing else."""
    try:
        return read(kind, value, closed=True)
    except ValueError as wrong:
        raise WrongTarget("The reply is not this item's shape.") from wrong


def target_of(text: str) -> ItemRef:
    """A target as sent or stored, read once; what names no item is refused here."""
    try:
        return ItemRef.parse(text)
    except RefError:
        raise WrongTarget("Choose an existing item by its canonical item key.") from None


class Drafting[R: ItemRef](ABC):
    """How a model drafts one kind of item."""

    @abstractmethod
    def shown(self, node: Node, ref: R) -> dict[str, Any]:
        """What the item is now, as JSON: what a model is shown and a score is bound to."""

    @abstractmethod
    def reply(self, node: Node, ref: R) -> type:
        """The class a redraft is read as."""

    @abstractmethod
    def redraft(self, node: Node, ref: R, value: dict[str, Any]) -> Edit:
        """The edit that puts the model's reply in place; refused if it changes what it may not."""


class _Blocks(Drafting[BlockRef]):
    def _block(self, node: Node, ref: BlockRef) -> Block:
        block = cast(Block, ref.find(node))
        if not block.drafted:
            raise WrongTarget("Open the question or figure editor to draft this item.")
        return block

    def shown(self, node: Node, ref: BlockRef) -> dict[str, Any]:
        return dict(self._block(node, ref).json)

    def reply(self, node: Node, ref: BlockRef) -> type:
        return Block.KINDS[self._block(node, ref).kind]

    def redraft(self, node: Node, ref: BlockRef, value: dict[str, Any]) -> Edit:
        if value.get("kind") != self._block(node, ref).kind:
            raise WrongTarget("The proposal must keep this block's kind.")
        try:
            proposed = Block.of(value)
        except ValueError as wrong:
            raise WrongTarget("The reply is not a block of this kind.") from wrong
        return UpdateBlock(at=ref.at, block=proposed)


class _Tries(Drafting[TryRef]):
    def shown(self, node: Node, ref: TryRef) -> dict[str, Any]:
        return cast(dict[str, Any], as_json(ref.find(node)))

    def reply(self, node: Node, ref: TryRef) -> type:
        return TryQuestion

    def redraft(self, node: Node, ref: TryRef, value: dict[str, Any]) -> Edit:
        given = checked(TryQuestion, value)
        if given.id != ref.question:
            raise WrongTarget("The proposal must keep this question's id.")
        at = next(
            i
            for i, block in enumerate(node.blocks)
            if isinstance(block, TryBlock) and block.question == given.id
        )
        return UpdateBlock(at=at, block=TryBlock(given.id), question=given)


class _Exams(Drafting[ExamRef]):
    def shown(self, node: Node, ref: ExamRef) -> dict[str, Any]:
        return cast(dict[str, Any], as_json(ref.find(node)))

    def reply(self, node: Node, ref: ExamRef) -> type:
        return ExamQuestion

    def redraft(self, node: Node, ref: ExamRef, value: dict[str, Any]) -> Edit:
        given = checked(ExamQuestion, value)
        if given.id != ref.question:
            raise WrongTarget("The proposal must keep this exam question's id.")
        held = cast(ExamQuestion, ref.find(node)).answer
        if (isinstance(held, Varied) or isinstance(given.answer, Varied)) and given.answer != held:
            raise WrongTarget("A redraft keeps how a question varies.")
        return UpdateExamQuestion(question_id=given.id, question=given)


class _Problems(Drafting[ProblemRef]):
    def shown(self, node: Node, ref: ProblemRef) -> dict[str, Any]:
        return {"text": cast(ProblemFile, ref.find(node)).text}

    def reply(self, node: Node, ref: ProblemRef) -> type:
        return dict

    def redraft(self, node: Node, ref: ProblemRef, value: dict[str, Any]) -> Edit:
        if set(value) != {"text"}:
            raise WrongTarget("This proposal cannot edit that target.")
        kit = cast(ProblemFile, ref.find(node)).kit
        result = SetProblem(text=value["text"]).apply(node)
        if result.problem is None or result.problem.kit != kit:
            raise WrongTarget("A problem redraft keeps its existing kit.")
        return SetProblem(text=value["text"])


class _Figures(Drafting[FigureRef]):
    def shown(self, node: Node, ref: FigureRef) -> dict[str, Any]:
        return dict(yaml.safe_load(cast(FigureFile, ref.find(node)).text))

    def reply(self, node: Node, ref: FigureRef) -> type:
        return dict

    def redraft(self, node: Node, ref: FigureRef, value: dict[str, Any]) -> Edit:
        component = self.shown(node, ref)["component"]
        return SetFigure(stem=ref.stem, text=figure_text(value, component))


DRAFTED: dict[type[ItemRef], Drafting[Any]] = {
    BlockRef: _Blocks(),
    TryRef: _Tries(),
    ExamRef: _Exams(),
    ProblemRef: _Problems(),
    FigureRef: _Figures(),
}


def _drafting(node: Node, ref: ItemRef) -> Drafting[Any]:
    found = DRAFTED.get(type(ref))
    if found is None:
        raise WrongTarget("This is not a supported drafting target.")
    try:
        ref.find(node)
    except RefError:
        raise WrongTarget("Choose an existing item by its canonical item key.") from None
    return found


@model_values()
def payload(node: Node, target: str | ItemRef) -> dict[str, Any]:
    """What the item is now, as JSON: what a model is shown and a score is bound to."""
    ref = target if isinstance(target, ItemRef) else target_of(target)
    return _drafting(node, ref).shown(node, ref)


def reply_type(node: Node, target: str) -> type:
    ref = target_of(target)
    return _drafting(node, ref).reply(node, ref)


def figure_text(value: dict[str, Any], component: str) -> str:
    if (
        set(value) - {"component", "alt", "data", "source", "interact"}
        or value.get("component") != component
    ):
        raise WrongTarget("A figure proposal keeps its selected component and authored fields.")
    text = yaml.safe_dump(value, sort_keys=False, allow_unicode=True)
    figure, findings = read_figure("proposal", text, file="figures/proposal.yaml")
    if figure is None:
        raise InvalidEdit(
            "The proposed figure does not validate.",
            problems=findings,
        )
    return text


@model_values()
def candidate_edit(node: Node, target: str, value: dict[str, Any]) -> Edit:
    """The edit a proposal's chosen value makes."""
    ref = target_of(target)
    return _drafting(node, ref).redraft(node, ref, value)


@model_values()
def add_candidate(node: Node, candidate: dict[str, Any]) -> Edit:
    return SetResources(resources=(*node.resources, checked(Resource, candidate)))
