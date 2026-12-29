"""Provenance follows edits and normalization; identical content is not identity."""

from dataclasses import replace
from typing import Any

from code_schema import BlockRef, CalloutBlock, Level, Node, TextBlock
from code_schema.edits import DeleteBlock, InsertBlock, MoveBlock, UpdateBlock
from code_schema.provenance import Provenance, fingerprints, read_provenance, write_provenance

R = "12345678-1234-4234-8234-123456789abc"


def tracked() -> Node:
    blocks = [
        TextBlock("Same.\n"),
        CalloutBlock("between", "Between.\n", "caveat"),
        TextBlock("Same.\n"),
    ]
    node = Node(
        id="test",
        title="Test",
        claim="Count windows.",
        region="biology",
        level=Level.FOUNDATIONS,
        minutes=5,
        blocks=tuple(blocks),
    )
    public: dict[str, Any] = {
        "version": 1,
        "receipts": {
            R: {
                "model": "openai/local",
                "prompt_id": "draft-block@1",
                "settings": {},
                "sources": [],
            }
        },
        "items": {"block/2": {"fingerprint": fingerprints(node)[BlockRef(2)], "receipts": [R]}},
    }
    return replace(node, provenance=Provenance.of(public))


def test_an_identical_block_moved_keeps_only_its_own_origin() -> None:
    node = MoveBlock(at=2, to=0).run(tracked())
    assert node.provenance is not None
    # Moving makes the two text blocks adjacent: canonical normalization combines them.
    assert list(node.provenance.items) == [BlockRef(0)]
    assert read_provenance(write_provenance(node.provenance), node)[1] == []


def test_deleting_between_text_preserves_the_combined_origin() -> None:
    node = DeleteBlock(at=1).run(tracked())
    assert node.provenance is not None
    assert list(node.provenance.items) == [BlockRef(0)]


def test_a_human_update_and_insert_keep_the_original_receipt() -> None:
    node = UpdateBlock(at=2, block=TextBlock("Corrected.\n")).run(tracked())
    node = InsertBlock(at=0, block=CalloutBlock("before", "Before.\n", "caveat")).run(node)
    assert node.provenance is not None
    assert list(node.provenance.items) == [BlockRef(3)]
    assert node.provenance.items[BlockRef(3)].receipts == (R,)
