"""What the web app takes from here rather than writing again: lists and limits, carried in the
OpenAPI document as `x-vocabulary`, which `npm run api-types` turns into
apps/web/src/api/vocabulary.ts (one-representation spec, N4)."""

from dataclasses import fields
from typing import Any

from code_api.accounts.roles import Role
from code_api.config.limits import MAX_GOALS, MIN_PASSWORD
from code_schema import Block, ItemRef, Level
from code_schema.answers import STEPS
from code_schema.exam import MIN_EXAM
from code_schema.images import MAX_IMAGE_BYTES, OFFERED_LICENCES
from code_schema.links import MAX_PEERS
from code_schema.node import MAX_MINUTES
from code_schema.questions import MAX_HINTS
from code_schema.vocabulary import CALLOUT_KINDS, DISPLAYS, LINK_KINDS, RESOURCE_KINDS

# Each list by the name it has in TypeScript, with the type there that its words are.
LISTS: dict[str, tuple[str, list[str]]] = {
    "LEVELS": ("Level", [level.value for level in Level]),
    "ROLES": ("Role", [role.value for role in Role]),
    "CALLOUT_KINDS": ("CalloutKind", list(CALLOUT_KINDS)),
    "RESOURCE_KINDS": ("ResourceKind", list(RESOURCE_KINDS)),
    "LINK_KINDS": ("LinkKind", list(LINK_KINDS)),
    "DISPLAYS": ("Display", list(DISPLAYS)),
    "DRAFTED_BLOCKS": ("BlockKind", [k for k, block in Block.KINDS.items() if block.drafted]),
    "LICENCES": ("string", list(OFFERED_LICENCES)),
}
# The field each kind of block carries its text in.
BLOCK_TEXT = {kind: block.carries for kind, block in Block.KINDS.items()}
# Each kind of item a ref names, by kind: its fields, a place in a list or a name (part 7 spec, E2).
ITEM_REFS = {
    kind: {each.name: "place" if each.type in ("int", int) else "name" for each in fields(ref)}
    for kind, ref in ItemRef.KINDS.items()
}
LIMITS = {
    "minutes": MAX_MINUTES,
    "hints": MAX_HINTS,
    "steps": {"least": STEPS[0], "most": STEPS[1]},
    "examQuestions": MIN_EXAM,
    "peers": MAX_PEERS,
    "goals": MAX_GOALS,
    "password": MIN_PASSWORD,
    "imageBytes": MAX_IMAGE_BYTES,
}

OPENAPI: dict[str, Any] = {
    "x-vocabulary": {
        "lists": {name: {"type": of, "words": words} for name, (of, words) in LISTS.items()},
        "limits": LIMITS,
        "blockText": BLOCK_TEXT,
        "itemRefs": ITEM_REFS,
    }
}
