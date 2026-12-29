"""An item of a node is an `ItemRef`, read and written in one place (part 7 spec, E2)."""

import json
from dataclasses import fields
from typing import Any

import pytest
from places import FIXTURES

from code_schema import CalloutBlock, Level, Node, TextBlock
from code_schema.refs import BlockRef, ExamRef, ItemRef, RefError

CASES: dict[str, Any] = json.loads((FIXTURES / "item-refs.json").read_text())


def _as_case(ref: ItemRef) -> dict[str, Any]:
    return {"kind": ref.kind} | {f.name: getattr(ref, f.name) for f in fields(ref)}


@pytest.mark.parametrize("case", CASES["read"], ids=lambda case: case["text"])
def test_reads_each_case(case: dict[str, Any]) -> None:
    ref = ItemRef.parse(case["text"])
    assert _as_case(ref) == case["ref"]
    assert str(ref) == case["text"]


@pytest.mark.parametrize("text", CASES["refused"])
def test_refuses_each_case(text: str) -> None:
    with pytest.raises(RefError):
        ItemRef.parse(text)


def test_every_kind_has_a_case() -> None:
    assert set(ItemRef.KINDS) == {case["ref"]["kind"] for case in CASES["read"]}


def _node() -> Node:
    blocks = (TextBlock("One.\n"), CalloutBlock("c", "Two.\n", "caveat"))
    return Node(
        id="n",
        title="N",
        claim="A claim.",
        region="biology",
        level=Level.FOUNDATIONS,
        minutes=5,
        blocks=blocks,
    )


def test_find_gives_the_item() -> None:
    node = _node()
    assert BlockRef(1).find(node) == node.blocks[1]


@pytest.mark.parametrize(("ref", "named"), [(ExamRef("nope"), "nope"), (BlockRef(99), "99")])
def test_find_names_what_is_missing(ref: ItemRef, named: str) -> None:
    with pytest.raises(RefError, match=named):
        ref.find(_node())


def test_a_block_is_named_by_its_ref() -> None:
    assert _node().blocks[0].key(0) == BlockRef(0)
