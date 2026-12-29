"""A figure's checks and what it derives, over every kit (M6.4 spec, M6FG.2; part 8 spec, K3).

The kits are classes in `kit.py`'s registry; this module reads them in, and asks the one a figure
names. A schema only widens once content uses it; a change that would refuse a file that was valid
is a new component name.
"""

from collections.abc import Mapping

# Each kit registers itself as its module is read: importing them is what fills FigureKit.KITS.
from code_figures import (  # noqa: F401
    chart,
    compare_graphs,
    flow,
    graph_artifacts,
    kmer_graph,
    kmer_window,
    read_tiling,
    table,
    track,
)
from code_figures.findings import BOUND, NOT_ALLOWED, WRONG, Finding
from code_figures.kit import Data, FigureKit
from code_figures.kmers import SHORT, TOO_MANY
from code_figures.schema import validate
from code_figures.tasks import NO_TASK, fields_findings

UNKNOWN = "CS1001"  # a component nobody built

# The codes every kit may give (the schema's, a task's, the k-mer kits' shared ones), then each
# kit's own.
SHARED: frozenset[str] = frozenset({UNKNOWN, NOT_ALLOWED, WRONG, BOUND, NO_TASK, SHORT, TOO_MANY})
CODES: frozenset[str] = SHARED.union(*(kit.codes for kit in FigureKit.KITS.values()))


def checked(
    component: str, data: object, interact: object = None
) -> tuple[list[Finding], dict[str, object] | None]:
    """The figure's findings and, when it has none, what it derives (`derived`), worked out once:
    the schema's findings; the component's own checks only once the schema has none; then, with
    `interact`, its task's (M6FA.2), only once the data has none."""
    found = FigureKit.KITS.get(component)
    if found is None:
        named = ", ".join(sorted(FigureKit.KITS))
        return [Finding(UNKNOWN, "component", f"{component} is not a component ({named})")], None
    problems = validate(found.schema, data)
    if problems or not isinstance(data, Mapping):
        return problems, None
    problems = found.check(data)
    if problems:
        return problems, None
    computed = found.derive(data)
    if interact is None:
        return [], computed
    problems = fields_findings(found.tasks, interact)
    if problems:
        return problems, None
    assert isinstance(interact, Mapping)
    task = found.tasks[str(interact["task"])]
    problems = task.check(data, computed, interact)
    if problems:
        return problems, None
    accept, wrong = task.answer(data, computed, interact)
    computed["answer"] = {"accept": accept, "wrong": wrong}
    return [], computed


def figure_findings(component: str, data: object, interact: object = None) -> list[Finding]:
    """The figure's findings alone (`checked`)."""
    return checked(component, data, interact)[0]


def derived(
    component: str, data: Data, interact: Mapping[str, object] | None = None
) -> dict[str, object]:
    """What the page draws and nobody writes; only for data with no findings. With a task, its
    `answer`: every right selection, and one wrong one (M6FA.2)."""
    found = FigureKit.KITS[component]
    computed = found.derive(data)
    if interact is not None:
        accept, wrong = found.tasks[str(interact["task"])].answer(data, computed, interact)
        computed["answer"] = {"accept": accept, "wrong": wrong}
    return computed
