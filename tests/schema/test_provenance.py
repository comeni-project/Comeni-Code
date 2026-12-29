"""Public receipts are closed, bound to content, and round-trip without private draft evidence."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from code_schema import BlockRef, Level, Node, NodeRef, blocks_of, read_node, write_node_folder
from code_schema.provenance import (
    Binding,
    Provenance,
    Receipt,
    fingerprints,
    items,
    read_provenance,
    write_provenance,
)

NODE = Node(
    id="test",
    title="Test",
    claim="Count the windows.",
    region="biology",
    level=Level.FOUNDATIONS,
    minutes=5,
    blocks=blocks_of("Two windows.\n"),
)
RECEIPT = "12345678-1234-4234-8234-123456789abc"


def receipt() -> dict[str, Any]:
    return {
        "version": 1,
        "receipts": {
            RECEIPT: {
                "model": "openai/local",
                "prompt_id": "draft-block@1",
                "settings": {"timeout": 60},
                "sources": [{"hash": "a" * 64}],
            }
        },
        "items": {
            "block/0": {"fingerprint": fingerprints(NODE)[BlockRef(0)], "receipts": [RECEIPT]}
        },
    }


def test_round_trip_and_optional_removal(tmp_path: Path) -> None:
    value = Provenance.of(receipt())
    text = write_provenance(value)
    parsed, problems = read_provenance(text, NODE)
    assert parsed == value and problems == []
    folder = tmp_path / "test"
    write_node_folder(replace(NODE, provenance=value), folder)
    again, problems = read_node(folder, regions={"biology"}, root=tmp_path)
    assert problems == [] and again is not None and again.provenance == value
    assert (folder / "provenance.json").read_text() == text
    write_node_folder(NODE, folder)
    assert not (folder / "provenance.json").exists()


@pytest.mark.parametrize("broken", ['{"version":1,"version":1}', '{"version":NaN}'])
def test_ambiguous_json_is_refused(broken: str) -> None:
    assert read_provenance(broken, NODE)[1][0].code == "CS1200"


@pytest.mark.parametrize("field", ["user", "email", "token", "excerpt", "raw_candidate"])
def test_private_fields_never_enter_a_public_receipt(field: str) -> None:
    value = receipt()
    value["receipts"][RECEIPT][field] = "private"
    assert read_provenance(json.dumps(value), NODE)[1][0].code == "CS1201"


def test_bad_targets_and_receipt_references_are_refused() -> None:
    value = receipt()
    changed = replace(NODE, blocks=blocks_of("Three windows.\n"))
    assert read_provenance(json.dumps(value), changed)[1][0].code == "CS1202"
    value["items"]["block/0"]["receipts"] = ["missing"]
    assert read_provenance(json.dumps(value), NODE)[1][0].code == "CS1203"
    value["version"] = 2
    assert read_provenance(json.dumps(value), NODE)[1][0].code == "CS1201"


def test_an_unreadable_public_file_is_a_diagnostic(tmp_path: Path) -> None:
    folder = tmp_path / "test"
    write_node_folder(NODE, folder)
    (folder / "provenance.json").write_bytes(b"\xff")
    node, problems = read_node(folder, regions={"biology"}, root=tmp_path)
    assert node is None and problems[0].code == "CS0022"


WRITTEN = {
    "version": 1,
    "receipts": {
        RECEIPT: {
            "model": "openai/local",
            "prompt_id": "draft-block@1",
            "settings": {"temperature": None, "timeout": 60},
            "sources": [{"hash": "b" * 64, "title": "A page", "url": "https://example.org"}],
        }
    },
    "items": {
        "block/0": {
            "fingerprint": fingerprints(NODE)[BlockRef(0)],
            "receipts": [RECEIPT],
            "baseline": RECEIPT,
        }
    },
}


def test_a_written_file_reads_and_writes_back_byte_for_byte() -> None:
    text = write_provenance(Provenance.of(WRITTEN))
    parsed, problems = read_provenance(text, NODE)
    assert problems == [] and parsed is not None
    assert write_provenance(parsed) == text
    assert json.loads(text) == WRITTEN


def test_the_classes_hold_it_typed() -> None:
    parsed = Provenance.of(WRITTEN)
    receipt = parsed.receipts[RECEIPT]
    assert isinstance(receipt, Receipt) and receipt.sources[0].title == "A page"
    assert receipt.sources[0].licence is None
    assert parsed.binding(BlockRef(0)) == Binding(
        fingerprint=WRITTEN["items"]["block/0"]["fingerprint"],  # type: ignore[index]
        receipts=(RECEIPT,),
        baseline=RECEIPT,
    )
    assert parsed.binding(BlockRef(1)) is None


def test_a_file_s_items_are_keyed_by_typed_refs() -> None:
    """Part 8, R3: a key is parsed once, where the file is read, and written once."""
    parsed = Provenance.of(WRITTEN)
    assert list(parsed.items) == [BlockRef(0)]


def test_an_item_key_that_is_no_ref_is_refused() -> None:
    unreadable = {**WRITTEN, "items": {"no such item": WRITTEN["items"]["block/0"]}}  # type: ignore[index]
    parsed, problems = read_provenance(json.dumps(unreadable), NODE)
    assert parsed is None and [problem.code for problem in problems] == ["CS1202"]


def test_items_are_named_by_refs() -> None:
    assert set(items(NODE)) == {NodeRef(), BlockRef(0)}


def test_labels_that_do_not_follow_the_blocks_are_a_clear_error() -> None:
    """#579: an edit whose labels miscount its blocks was an `assert` (skipped under -O)."""
    from code_schema.provenance import LabelsDoNotFollow, carry_origins

    before = replace(NODE, provenance=Provenance.of(receipt()))
    after = replace(NODE, blocks=blocks_of("Two windows.\n\n:::{math}\nx\n:::\n"))
    with pytest.raises(LabelsDoNotFollow):
        carry_origins(before, after, [(NODE.blocks[0], [BlockRef(0)])])
