"""One captured target to one validated edit; model output never selects a tool or path."""

import re
from typing import Any, cast

import yaml

from code_api.codec import as_json, read
from code_api.studio.ai_refusals import InvalidEdit, WrongTarget, model_values
from code_schema import Block, ExamQuestion, Node, Resource, TryBlock, TryQuestion, Varied
from code_schema.edits import (
    set_figure,
    set_problem,
    set_resources,
    update_block,
    update_exam_question,
)
from code_schema.figures import read_figure


def checked[T](kind: type[T], value: dict[str, Any]) -> T:
    """A model's reply as one of the format's classes, holding nothing else."""
    try:
        return read(kind, value, closed=True)
    except ValueError as wrong:
        raise WrongTarget("The reply is not this item's shape.") from wrong


@model_values()
def payload(node: Node, target: str) -> dict[str, Any]:
    """What the item is now, as JSON: what a model is shown and a score is bound to."""
    if target.startswith("block/") and (
        re.fullmatch(r"block/(0|[1-9][0-9]*)", target) is None
        or int(target[6:]) >= len(node.blocks)
    ):
        raise WrongTarget("Choose an existing block by its canonical item key.")
    if target.startswith("block/"):
        block = node.blocks[int(target[6:])]
        if not block.drafted:
            raise WrongTarget("Open the question or figure editor to draft this item.")
        return dict(block.json)
    if target.startswith("try/"):
        return cast(dict[str, Any], as_json(next(q for q in node.questions if q.id == target[4:])))
    if target.startswith("resource/"):
        at = int(target[9:])
        if at < 0 or at >= len(node.resources):
            raise WrongTarget("Choose an existing resource by its canonical key.")
        return cast(dict[str, Any], as_json(node.resources[at]))
    if target.startswith("exam/"):
        return cast(dict[str, Any], as_json(next(q for q in node.exam if q.id == target[5:])))
    if target == "problem" and node.problem is not None:
        return {"text": node.problem.text}
    if target.startswith("figure/"):
        figure = next(f for f in node.figures if f.stem == target[7:])
        return dict(yaml.safe_load(figure.text))
    raise WrongTarget("This is not a supported drafting target.")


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
def apply_candidate(node: Node, target: str, value: dict[str, Any]) -> Node:
    if target.startswith("block/"):
        at = int(target[6:])
        current = node.blocks[at]
        if value.get("kind") != current.kind or not current.drafted:
            raise WrongTarget("The proposal must keep this block's kind.")
        try:
            proposed = Block.of(value)
        except ValueError as wrong:
            raise WrongTarget("The reply is not a block of this kind.") from wrong
        return update_block(node, at, proposed)
    if target.startswith("try/"):
        given = checked(TryQuestion, value)
        if given.id != target[4:]:
            raise WrongTarget("The proposal must keep this question's id.")
        at = next(
            i
            for i, block in enumerate(node.blocks)
            if isinstance(block, TryBlock) and block.question == given.id
        )
        return update_block(node, at, TryBlock(given.id), given)
    if target.startswith("exam/"):
        given_exam = checked(ExamQuestion, value)
        if given_exam.id != target[5:]:
            raise WrongTarget("The proposal must keep this exam question's id.")
        held = next(q for q in node.exam if q.id == given_exam.id).answer
        if (isinstance(held, Varied) or isinstance(given_exam.answer, Varied)) and (
            given_exam.answer != held
        ):
            raise WrongTarget("A redraft keeps how a question varies.")
        return update_exam_question(node, given_exam.id, given_exam)
    if target == "problem" and node.problem is not None and set(value) == {"text"}:
        result = set_problem(node, value["text"])
        if result.problem is None or result.problem.kit != node.problem.kit:
            raise WrongTarget("A problem redraft keeps its existing kit.")
        return result
    if target.startswith("figure/"):
        component = payload(node, target)["component"]
        return set_figure(node, target[7:], figure_text(value, component))
    raise WrongTarget("This proposal cannot edit that target.")


@model_values()
def add_candidate(node: Node, candidate: dict[str, Any]) -> Node:
    return set_resources(node, [*node.resources, checked(Resource, candidate)])
