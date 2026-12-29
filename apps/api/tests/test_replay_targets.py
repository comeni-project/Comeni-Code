"""A proposal whose target is no item (a resource suggestion's `resources`) is never replayed, even
when the draft's base revision has provenance (part 8's review: parsing its target raised)."""

from types import SimpleNamespace
from typing import Any, cast

from code_api.assist._running import replayed
from code_api.assist.models import DraftProposal
from code_schema import BlockRef, Level, Node, blocks_of
from code_schema.provenance import Binding, Provenance

NODE = Node(
    id="n",
    title="N",
    claim="A claim.",
    region="biology",
    level=Level.FOUNDATIONS,
    minutes=5,
    blocks=blocks_of("One.\n"),
)
HELD = Provenance(receipts={}, items={BlockRef(0): Binding(fingerprint="f", receipts=("r",))})


def test_a_resource_suggestion_on_a_node_with_provenance_is_not_replayed() -> None:
    proposal = SimpleNamespace(
        kind="resource",
        target="resources",
        context={"current": {}},
        base_revision=SimpleNamespace(provenance=HELD),
    )
    value: dict[str, Any] = {"url": "https://example.org"}
    replay = replayed(cast(DraftProposal, proposal), NODE, value)
    assert replay.value == value and replay.conflicts == []
