"""A figure kit is one class (part 8 spec, K3): defining it registers it, and it holds its schema,
its starter, its checks, what it derives and its tasks."""

from pathlib import Path

import pytest

from code_figures import CODES, derived, figure_findings
from code_figures.kit import FigureKit

NAMES = {
    "chart",
    "compare-graphs",
    "flow",
    "graph-artifacts",
    "kmer-graph",
    "kmer-window",
    "read-tiling",
    "sequence-track",
    "table",
}
SCHEMAS = Path(__file__).resolve().parents[2] / "packages/code-figures/src/code_figures/schemas"


def test_every_kit_is_registered() -> None:
    assert set(FigureKit.KITS) == NAMES


@pytest.mark.parametrize("name", sorted(NAMES))
def test_a_kit_holds_its_schema_and_a_starter_that_reads(name: str) -> None:
    kit = FigureKit.KITS[name]
    assert (SCHEMAS / f"{name}.json").exists() and kit.schema["type"] == "object"
    assert figure_findings(name, kit.starter) == []
    assert isinstance(derived(name, kit.starter), dict)


def test_the_codes_are_each_kits_and_the_shared_ones() -> None:
    assert {
        "CS1001",
        "CS1002",
        "CS1003",
        "CS1004",
        "CS1005",
        "CS1006",
        "CS1007",
        "CS1008",
        "CS1009",
        "CS1010",
        "CS1011",
        "CS1012",
        "CS1013",
        "CS1014",
        "CS1015",
        "CS1016",
        "CS1028",
        "CS1030",
        "CS1031",
        "CS1032",
    } == CODES
    assert set().union(*(kit.codes for kit in FigureKit.KITS.values())) <= CODES
