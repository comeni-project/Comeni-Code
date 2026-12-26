"""A node's problem in the index (M6.7 spec, M6PR.6): stored with its computed sample, read back
whole by the live index. The learner's page is test_learner_problem.py's. Needs Postgres."""

import pytest
from altered import altered
from places import SALMON

from code_api.content import live
from code_api.content.index import rebuild_index
from code_schema import read_content

pytestmark = pytest.mark.django_db


def test_a_rebuild_stores_the_problem_and_its_sample() -> None:
    rebuild_index(SALMON)
    node = live.node("de-bruijn-graphs")
    assert node is not None and node.problem is not None
    folder = SALMON / "algorithms" / "de-bruijn-graphs"
    assert node.problem.text == (folder / "problem.yaml").read_text()
    assert (node.problem.title, node.problem.rung, node.problem.kit) == (
        "Construct a de Bruijn graph",
        3,
        "de-bruijn-edges",
    )
    assert node.problem.sample.dataset.text.startswith("3\n")
    assert "->" in node.problem.sample.answer
    assert sum(n.problem is not None for n in live.current().nodes.values()) == 1


def test_the_index_gives_the_problem_back() -> None:
    rebuild_index(SALMON)
    node = live.node("de-bruijn-graphs")
    assert node is not None
    assert node.problem == read_content(SALMON).nodes["de-bruijn-graphs"].problem


def test_a_problem_a_tightened_kit_refuses_still_reads_back(
    monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest
) -> None:
    """#420: after a deploy that tightens a kit, the index still gives the node back, problem and
    all; a draft's own read is where the problem is refused, as for a dropped registry (#173)."""

    from code_problems import registry

    from code_schema import problem_file

    rebuild_index(SALMON)
    sample = read_content(SALMON).nodes["de-bruijn-graphs"].problem.sample  # type: ignore[union-attr]
    kit = registry.KITS["de-bruijn-edges"]
    monkeypatch.setitem(registry.KITS, kit.name, altered(kit, max_bytes=10))
    problem_file._run.cache_clear()  # noqa: SLF001 — the tightened kit reads afresh
    request.addfinalizer(problem_file._run.cache_clear)  # nor does it outlast this test
    node = live.node("de-bruijn-graphs")
    assert node is not None and node.problem is not None
    assert (
        node.problem.text
        == (SALMON / "algorithms" / "de-bruijn-graphs" / "problem.yaml").read_text()
    )
    assert node.problem.sample == sample
