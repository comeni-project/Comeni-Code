"""An item's ref crosses the one codec as its written form, `block/3` (second audit, part 8, R3):
provenance is keyed by typed refs in Python and by strings in JSON, the database and the API."""

import pytest

from code_api.codec import as_json, read
from code_schema.provenance import Binding, Provenance
from code_schema.refs import BlockRef, FigureRef, NodeRef

HELD = Provenance(
    receipts={},
    items={
        NodeRef(): Binding(fingerprint="a", receipts=("r",)),
        BlockRef(3): Binding(fingerprint="b", receipts=("r",)),
        FigureRef("chart"): Binding(fingerprint="c", receipts=("r",)),
    },
)


def test_a_ref_is_written_as_its_text() -> None:
    assert list(as_json(HELD)["items"]) == ["node", "block/3", "figure/chart"]


def test_it_reads_back_typed() -> None:
    again = read(Provenance, as_json(HELD))
    assert again == HELD
    assert list(again.items) == [NodeRef(), BlockRef(3), FigureRef("chart")]


def test_a_key_that_names_no_item_is_refused() -> None:
    written = as_json(HELD)
    written["items"]["no such item"] = written["items"].pop("block/3")
    with pytest.raises(ValueError):
        read(Provenance, written)
