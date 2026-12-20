"""The one cycle finder (one-representation spec, part 4)."""

from code_graph import Ring, rings


def test_a_graph_without_cycles_has_no_rings() -> None:
    assert rings({"a": ["b", "c"], "b": ["c"], "c": []}) == []


def test_a_long_ring_is_found_without_recursion() -> None:
    chain = {f"n{i:04}": [f"n{i + 1:04}"] for i in range(5000)}
    chain["n5000"] = ["n0000"]
    (ring,) = rings(chain)
    assert len(ring.ids) == 5002 and ring.more == 0


def test_a_tangle_is_one_ring_the_shortest_through_its_first_id() -> None:
    (ring,) = rings({"a": ["b", "d"], "b": ["c"], "c": ["a"], "d": ["a"]})
    assert ring == Ring(("a", "d", "a"), more=2)
    assert str(ring) == "a → d → a"


def test_tangles_come_in_the_order_of_their_first_ids() -> None:
    found = rings({"z": ["y"], "y": ["z"], "b": ["a"], "a": ["b"], "off": ["a"]})
    assert [ring.ids[0] for ring in found] == ["a", "y"]


def test_an_id_that_follows_itself_is_a_ring() -> None:
    assert rings({"a": ["a"]}) == [Ring(("a", "a"), more=0)]


def test_a_successor_outside_the_graph_is_no_cycle() -> None:
    assert rings({"a": ["gone"]}) == []
