"""Goal suggestions for a learner's words, constrained to reviewed nodes already in the index
(invariant 1: a model suggests targets, the learner confirms; W9). A feature of the content, not of
the gateway, which it calls."""

import json
from importlib.resources import files

from code_api.ai import services as gateway
from code_api.ai.schemas import GoalSelection
from code_api.ai.services import Refused
from code_api.content import live, reads
from code_api.content.schemas import ResultOut, SearchOut

PROMPT_ID = "goal-suggestions@1"
SEARCH_LIMIT = 10
CANDIDATE_LIMIT = 20
SUGGESTION_LIMIT = 3
MAX_QUERY_LENGTH = 240


def _candidate_cards(search: SearchOut) -> tuple[list[ResultOut], list[str]]:
    """Add reviewed related peers to ranked lexical results in a stable order."""
    index = live.current()
    candidate_ids = [item.id for item in search.results]
    for node_id in list(candidate_ids):
        node = index.nodes[node_id]
        for peer in node.related:
            if peer.node not in candidate_ids and len(candidate_ids) < CANDIDATE_LIMIT:
                candidate_ids.append(peer.node)
    cards = [reads.result(index, index.nodes[node_id]) for node_id in candidate_ids]
    return cards, candidate_ids


def _messages(query: str, candidates: list[ResultOut]) -> list[dict[str, str]]:
    instruction = (
        files("code_api.ai.prompts").joinpath("suggest-goals.v1.txt").read_text(encoding="utf-8")
    )
    payload = {
        "query": query,
        "candidates": [item.model_dump(mode="json") for item in candidates],
    }
    return [
        {"role": "system", "content": instruction},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]


def suggest(query: str) -> SearchOut:
    """Choose up to three IDs from deterministic search plus their human-authored peers."""
    found = reads.search(query, SEARCH_LIMIT)
    if not found.results:
        return found
    candidates, allowed = _candidate_cards(found)
    if not candidates:
        return found
    answer = gateway.call(
        "goal-suggestions",
        _messages(query, candidates),
        by=None,
        prompt_id=PROMPT_ID,
        reply=GoalSelection,
    )
    if isinstance(answer, Refused) or not isinstance(answer.value, GoalSelection):
        return found
    accepted: list[str] = []
    for identifier in answer.value.ids:
        if identifier in allowed and identifier not in accepted:
            accepted.append(identifier)
        if len(accepted) == SUGGESTION_LIMIT:
            break
    if not accepted:
        return found
    by_id = {item.id: item for item in candidates}
    return SearchOut(query=query, unmatched=found.unmatched, results=[by_id[i] for i in accepted])
