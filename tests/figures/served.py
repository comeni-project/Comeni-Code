"""What the server serves of figures, as JSON the web's tests read (part 8 spec, K6):
tests/fixtures/figures/served.json. The browser no longer derives anything, so its tests take what
code-figures derives, written here and held current by test_served.py."""

import json
from collections.abc import Mapping
from typing import Any

from places import FIXTURES

from code_figures import FigureKit, derived, figure_findings

SERVED = FIXTURES / "figures" / "served.json"

Data = dict[str, Any]


def _reads(*sequences: str) -> list[Data]:
    return [{"sequence": sequence} for sequence in sequences]


# The figures that ask a question, as a page receives them (M6.6b spec, M6FA.8): the de Bruijn
# page's trace and pick, and four small graphs drawn as options, marks hidden.
_ANSWERS: list[tuple[str, str, Data, Data | None]] = [
    (
        "trace-path",
        "kmer-graph",
        {"reads": _reads("ACGTT", "CGTTA", "GTTAG", "CGTC"), "k": 3, "highlight": "none"},
        {"task": "trace", "spells": "ACGTTAG"},
    ),
    (
        "error-bubble",
        "graph-artifacts",
        {
            "reads": _reads("ACGTTAGC", "ACGTTAGC", "ACGTCAGC", "ACGTTAGG"),
            "k": 3,
            "marks": "hidden",
        },
        {"task": "pick", "artifact": "bubble"},
    ),
    *(
        (stem, "graph-artifacts", {"reads": _reads(*reads), "k": 3, "marks": "hidden"}, None)
        for stem, reads in (
            ("options-tip", ("ACGTTAG", "ACGTTAG", "ACGTTC")),
            ("options-bubble", ("ACGTTAG", "ACGTTAG", "ACGATAG")),
            ("options-clean", ("ACGTTAG", "ACGTTAG")),
            ("options-loop", ("TACGACGT", "TACGACGT")),
        )
    ),
]


# Other data the web's tests draw, by component: what each derives is looked up, never worked out,
# in the browser (figures/served.fixture.ts, `derivedOf`).
BRANCH: Data = {"note": "another read — a branch", "sequence": "CGTC"}
_DRAWN: list[tuple[str, Data, Data | None]] = [
    (
        "graph-artifacts",
        {
            "k": 3,
            "marks": "hidden",
            "reads": _reads("ACGTTAGC", "ACGTTAGC", "ACGTCAGC", "ACGTTAGG"),
        },
        None,
    ),
    ("graph-artifacts", {"k": 3, "reads": _reads("ACGTT", "ACGTT", "ACGAA", "ACGAA")}, None),
    (
        "kmer-graph",
        {
            "highlight": "branches",
            "k": 3,
            "path": [1, 3],
            "reads": [*_reads("ACGTT", "CGTTA", "GTTAG"), BRANCH],
            "spell": "shown",
        },
        None,
    ),
    (
        "kmer-graph",
        {"highlight": "branches", "k": 3, "reads": _reads("AAAC", "ACGT", "ACGA")},
        None,
    ),
    ("kmer-graph", {"highlight": "none", "k": 3, "reads": _reads("ACGACGA")}, None),
    (
        "kmer-graph",
        {"highlight": "path", "k": 3, "path": [1, 2], "reads": _reads("ACGT", "GTAA")},
        None,
    ),
    (
        "kmer-graph",
        {
            "highlight": "path",
            "k": 3,
            "path": [1, 3],
            "reads": [
                {"note": "first read", "sequence": "ACGTT"},
                *_reads("CGTTA", "GTTAG"),
                BRANCH,
            ],
            "spell": "shown",
        },
        None,
    ),
    (
        "kmer-graph",
        {
            "highlight": "path",
            "k": 3,
            "path": [1, 3],
            "reads": [*_reads("ACGTT", "CGTTA", "GTTAG"), BRANCH],
            "spell": "hidden",
        },
        None,
    ),
    ("kmer-window", {"k": 4, "range": [3, 5], "read": "ACGTTAGCAT"}, None),
    # The composer's flow with an edge to a node there is not (a check the server makes, CS1007).
    (
        "flow",
        {
            "nodes": [{"id": "reads", "label": "reads"}, {"id": "kmers", "label": "k-mers"}],
            "edges": [{"from": "reads", "to": "kmrs"}],
        },
        None,
    ),
    # The kmer-graph starter, asked as a trace (the composer's Interaction step).
    *(
        (
            "kmer-graph",
            {
                "highlight": "none",
                "k": 3,
                "path": [1, 3],
                "reads": [*_reads("ACGTT", "CGTTA", "GTTAG"), BRANCH],
                "spell": "shown",
            },
            {"task": "trace", "spells": spells},
        )
        for spells in ("ACGTT", "ACGTTAG")
    ),
    (
        "kmer-graph",
        {
            "highlight": "none",
            "k": 3,
            "path": [1, 3],
            "reads": _reads("ACGTT", "CGTTA", "GTTAG", "CGTC"),
        },
        {"task": "trace", "spells": "ACGTTAG"},
    ),
]


def _kit(kit: FigureKit) -> Data:
    """As GET /api/studio/figure-kits answers it."""
    return {
        "name": kit.name,
        "data_schema": dict(kit.schema),
        "starter": dict(kit.starter),
        "derived": derived(kit.name, kit.starter),
        "tasks": [
            {"name": name, "fields_schema": dict(task.schema)} for name, task in kit.tasks.items()
        ],
    }


def _figure(stem: str, component: str, data: Data, interact: Mapping[str, object] | None) -> Data:
    """As a page receives a figure (FigureOut)."""
    figure: Data = {
        "stem": stem,
        "component": component,
        "alt": f"{stem}: a graph of k-mers.",
        "data": data,
        "derived": derived(component, data, interact),
        "source": None,
    }
    return figure if interact is None else {**figure, "interact": dict(interact)}


def _starters() -> list[tuple[str, Data, Data | None]]:
    """Each kit's starter, drawn as it is: what it derives and finds is asked, never assumed."""
    return [
        (kit.name, dict(kit.starter), None)
        for kit in sorted(FigureKit.KITS.values(), key=lambda kit: kit.name)
    ]


def served() -> str:
    kits = [_kit(kit) for kit in sorted(FigureKit.KITS.values(), key=lambda kit: kit.name)]
    answers = [_figure(*answer) for answer in _ANSWERS]
    drawn = [
        {
            "component": component,
            "data": data,
            "interact": interact,
            "derived": derived(component, data, interact),
            "findings": [
                {"code": found.code, "path": found.path, "message": found.message}
                for found in figure_findings(component, data, interact)
            ],
        }
        for component, data, interact in [*_starters(), *_DRAWN]
    ]
    return json.dumps({"kits": kits, "answers": answers, "drawn": drawn}, indent=2) + "\n"


if __name__ == "__main__":
    SERVED.write_text(served(), encoding="utf-8")
