"""Minimal captured context and installed, versioned prompt resources."""

import json
from typing import Any

from code_api.ai import services as gateway
from code_api.assist._kinds import ProposalKind
from code_api.assist.schemas import DraftAnswer
from code_schema import Node


def build_messages(
    prompt_id: str,
    node: Node,
    target: str,
    instruction: str,
    sources: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    current: dict[str, Any],
) -> list[dict[str, str]]:
    prompt = gateway.prompt(prompt_id).text
    kind = ProposalKind.by_prompt(prompt_id)
    if kind is None:
        raise gateway.NoSuchPrompt()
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
    kind.told(context, node, target, current)
    return [
        {"role": "system", "content": prompt},
        {"role": "user", "content": json.dumps(context, ensure_ascii=False, allow_nan=False)},
    ]
