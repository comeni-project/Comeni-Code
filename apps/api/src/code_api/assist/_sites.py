"""What every step of a proposal shares: which site and prompt a kind asks, and the check
that a proposed node still reads as itself."""

import hashlib

from code_api.assist._refusals import (
    InvalidEdit,
)
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft, Revision
from code_schema import Node, NodeFiles
from code_schema.figures import NEW
from code_schema.refs import FigureRef
from code_schema.writer import node_texts

SITES = {"block": "page-drafting", "resource": "resource-suggestion", "figure": "figure-data"}


PROMPTS = {"block": "draft-block@1", "resource": "suggest-resource@1", "figure": "draft-figure@1"}


EVALUATION_PROMPT = "block-evaluation@1"
# What a proposal for a figure not yet made is asked for: its stem is free only once it is made.


NEW_FIGURE = str(FigureRef(NEW))


def text_digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def validate(draft: Draft, base: Revision, node: Node) -> Node:
    files = NodeFiles(node_texts(node), drafts.images_of(base))
    again, findings = drafts.read(draft.node_id, draft.folder, files)
    if again is None or again != node:
        raise InvalidEdit(
            "The proposed content does not validate or round-trip.", problems=findings
        )
    return again
