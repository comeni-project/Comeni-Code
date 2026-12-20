"""Minimal captured context and installed, versioned prompt resources."""

import json
from importlib.resources import files
from typing import Any

from pydantic import TypeAdapter

from code_api.studio.ai_refusals import NoSuchPrompt, WrongTarget
from code_api.studio.ai_schemas import DraftAnswer
from code_schema import Block, Node

PROMPTS = {
    "draft-block@1": "draft-block.v1.txt",
    "suggest-resource@1": "suggest-resource.v1.txt",
    "draft-figure@1": "draft-figure.v1.txt",
}


# Told with an exam question a kit draws, whose answer is null and whose words hold its values.
VARIES = (
    "This question is drawn anew from a seed. In its stem and rationale, a name in double braces, "
    "as {{k}}, is a value its kit fills in, and {{answer}} is the answer, in the rationale only. "
    "Keep every name in double braces, change no other fact, and leave `variants` and the empty "
    "answer fields as they are."
)


def build_messages(
    prompt_id: str,
    node: Node,
    target: str,
    instruction: str,
    sources: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    current: dict[str, Any],
) -> list[dict[str, str]]:
    try:
        prompt = (
            files("code_api.ai.prompts").joinpath(PROMPTS[prompt_id]).read_text(encoding="utf-8")
        )
    except KeyError, OSError:
        raise NoSuchPrompt() from None
    context: dict[str, Any] = {
        "title": node.title,
        "claim": node.claim,
        "level": node.level.value,
        "target": target,
        "instruction": instruction,
        "current": current,
        "sources": sources,
        "candidates": candidates,
        "reply_schema": DraftAnswer.model_json_schema(),
    }
    if prompt_id == "draft-block@1":
        from code_schema import ExamQuestion, TryQuestion

        schema: type[Any] = (
            Block.KINDS[current["kind"]]
            if target.startswith("block/")
            else TryQuestion
            if target.startswith("try/")
            else ExamQuestion
        )
        if current.get("answer", {}).get("kind") == "varied":
            context["varies"] = VARIES
        context["item_schema"] = (
            {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}
            if target == "problem"
            else TypeAdapter(schema).json_schema()
        )
    if prompt_id == "draft-figure@1":
        from code_figures import COMPONENTS

        component = COMPONENTS.get(current.get("component", ""))
        if component is None:
            raise WrongTarget("Choose a known figure component first.")
        context["component_schema"] = component.schema
        context["example"] = component.starter
    return [
        {"role": "system", "content": prompt},
        {"role": "user", "content": json.dumps(context, ensure_ascii=False, allow_nan=False)},
    ]
