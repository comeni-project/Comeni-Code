"""Carrying origins through an edit takes a node's items once (part 7 spec, E5).

The audit (2026-12-19) found 318 body parses for one field; part 6 parses a body once, so what is
left to hold is how often an edit takes the node's items: once, after it.
"""

import pytest

from code_schema import BlockRef, Level, Node, TextBlock
from code_schema import provenance as module
from code_schema.edits import SetFields
from code_schema.provenance import Provenance, Receipt, attach

R = "12345678-1234-4234-8234-123456789abc"


def test_one_field_set_takes_the_items_once(monkeypatch: pytest.MonkeyPatch) -> None:
    blocks = tuple(TextBlock(f"Paragraph {n}.\n") for n in range(1))
    node = Node(
        id="n",
        title="N",
        claim="A claim.",
        region="biology",
        level=Level.FOUNDATIONS,
        minutes=5,
        blocks=blocks,
    )
    node = attach(node, BlockRef(0), R, Receipt("openai/local", "draft-block@1", {}, ()))
    assert isinstance(node.provenance, Provenance)
    calls = 0
    taken = module.items

    def counted(node: Node) -> object:
        nonlocal calls
        calls += 1
        return taken(node)

    monkeypatch.setattr(module, "items", counted)
    changed = SetFields(title="Another").run(node)
    assert changed.provenance is not None
    assert calls == 1
