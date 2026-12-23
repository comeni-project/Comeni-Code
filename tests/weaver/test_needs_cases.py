"""The needs walk is written twice (one-representation spec, N5): the weaver's, and the web's
RouteGraph. Both run these cases (`tests/fixtures/needs-cases.json`), so they cannot drift."""

import json

import pytest
from places import FIXTURES

from code_weaver.graph import Graph, Need, Topic
from code_weaver.weave import weave

CASES = json.loads((FIXTURES / "needs-cases.json").read_text(encoding="utf-8"))


def graph_of(case: dict[str, object]) -> Graph:
    topics = [
        Topic(
            id=topic["id"],
            region=topic["region"],
            level=topic["level"],
            needs=tuple(Need(node=need["node"], reason=need["reason"]) for need in topic["needs"]),
        )
        for topic in case["topics"]  # type: ignore[attr-defined]
    ]
    return Graph(topics, CASES["regions"], CASES["levels"])


@pytest.mark.parametrize("case", CASES["cases"], ids=[case["name"] for case in CASES["cases"]])
def test_the_weaver_answers_each_case(case: dict[str, object]) -> None:
    route = weave(graph_of(case), case["goals"], case["known"], case["forgotten"])  # type: ignore[arg-type]
    assert set(route.stops) == set(case["stops"])  # type: ignore[arg-type]
    needed_by = {stop: [need.node for need in route.needed_by[stop]] for stop in route.stops}
    assert {stop: sorted(ids) for stop, ids in needed_by.items()} == {
        stop: sorted(ids)
        for stop, ids in case["needed_by"].items()  # type: ignore[attr-defined]
    }


def test_the_weaver_refuses_a_cycle_as_the_web_does() -> None:
    from code_weaver.graph import GraphError

    round_ = [
        Topic(id="a", region="core", level="introductory", needs=(Need("b", "a needs b"),)),
        Topic(id="b", region="core", level="introductory", needs=(Need("a", "b needs a"),)),
    ]
    with pytest.raises(GraphError):
        Graph(round_, CASES["regions"], CASES["levels"])
