"""Question kits (M8.6 spec, V1–V3): a question's values drawn from a seed, its answer computed,
and the 20-seed check, watched failing on kits that are wrong on purpose."""

from collections.abc import Callable
from typing import Any

import pytest
from altered import altered
from code_problems.kit import Params
from code_problems.questions import QUESTION_KITS, Draw, DrawnOption, QuestionKit
from code_problems.questions.self_test import params_findings, question_self_test
from code_problems.rng import Rng, named

from code_figures import FigureKit

SEEDS = range(50)


def drawn(kit: str, seed: int, **params: Any) -> tuple[dict[str, Any], Draw]:
    found = QUESTION_KITS[kit]
    given = dict(found.example) | params
    return given, found.draw(given, named(seed, "a-question"))


@pytest.mark.parametrize("kit", QUESTION_KITS)
def test_a_seed_always_draws_the_same_question(kit: str) -> None:
    assert drawn(kit, 7) == drawn(kit, 7)
    assert len({repr(drawn(kit, seed)) for seed in SEEDS}) > 20


def test_two_questions_draw_apart_from_one_seed() -> None:
    assert named(3, "one").next() != named(3, "two").next()
    assert named(3, "one").next() == named(3, "one").next()


def test_kmer_count_is_a_count_by_hand() -> None:
    for seed in SEEDS:
        params, draw = drawn("kmer-count", seed)
        length, k = int(draw.values["length"]), int(draw.values["k"])
        assert params["length"][0] <= length <= params["length"][1]
        assert params["k"][0] <= k <= params["k"][1]
        read = "A" * length
        assert draw.answer == sum(1 for at in range(length) if len(read[at : at + k]) == k)


def test_kmer_walk_spells_its_walk() -> None:
    for seed in SEEDS:
        params, draw = drawn("kmer-walk", seed)
        walk = draw.values["walk"].split(" → ")
        assert isinstance(draw.answer, str)
        k = params["k"]
        assert [draw.answer[at : at + k] for at in range(len(draw.answer) - k + 1)] == walk
        assert len(set(walk)) == len(walk)


def test_every_declared_slot_is_drawn_and_no_other() -> None:
    for name, kit in QUESTION_KITS.items():
        _, draw = drawn(name, 1)
        assert set(draw.values) == set(kit.slots)


def shape(data: Any) -> str:
    """What a graph shows, told from its arrows alone: not the kit's own words for it."""
    computed = FigureKit.KITS["graph-artifacts"].derive(data)
    nodes, edges = computed["kmers"], computed["edges"]
    assert isinstance(nodes, list) and isinstance(edges, list)
    ends = [n for n in nodes if all(a != n for a, _ in edges)]
    splits = [n for n in nodes if sum(a == n for a, _ in edges) > 1]
    seen: set[str] = set()

    def loops(at: str, path: tuple[str, ...]) -> bool:
        if at in path:
            return True
        seen.add(at)
        return any(loops(b, (*path, at)) for a, b in edges if a == at)

    if any(loops(n, ()) for n in nodes):
        return "repeat"
    if not splits:
        return "clean"
    return "bubble" if len(ends) == 1 else "tip"


@pytest.mark.parametrize("asks", ["bubble", "tip", "clean", "repeat"])
@pytest.mark.parametrize("k", [3, 4])
def test_graph_artifact_draws_one_graph_of_each_shape(asks: str, k: int) -> None:
    places = set()
    for seed in SEEDS:
        _, draw = drawn("graph-artifact", seed, asks=asks, k=k, length=[2 * k + 1, 11])
        assert isinstance(draw.answer, tuple)
        shapes = [shape(option.figure.data) for option in draw.answer if option.figure]
        assert sorted(shapes) == ["bubble", "clean", "repeat", "tip"]
        assert [s == asks for s in shapes] == [option.right for option in draw.answer]
        places.add(shapes.index(asks))
    assert places == {0, 1, 2, 3}


def test_a_graphs_alt_lists_its_arrows_and_names_no_shape() -> None:
    for seed in SEEDS:
        _, draw = drawn("graph-artifact", seed)
        assert isinstance(draw.answer, tuple)
        for option in draw.answer:
            assert option.figure is not None
            alt = option.figure.alt
            assert len(alt) <= 300
            edges = FigureKit.KITS["graph-artifacts"].derive(option.figure.data)["edges"]
            assert isinstance(edges, list)
            assert all(f"{a} to {b}" for a, b in edges)
            assert alt.count(" to ") == len(edges)
            for word in ("bubble", "tip", "repeat", "loop", "error", "branch", "clean", "rejoin"):
                assert word not in alt.lower()


@pytest.mark.parametrize("kit", QUESTION_KITS.values(), ids=lambda kit: kit.name)
def test_each_example_passes_the_check(kit: QuestionKit) -> None:
    assert params_findings(kit, kit.example) == []
    for name in ("a-question", "another", "which-graph"):
        assert question_self_test(kit, kit.example, name) == []


def two_right(params: Params, rng: Rng) -> Draw:
    return Draw({}, tuple(DrawnOption(at < 2, text=f"{rng.below(900)}-{at}") for at in range(4)))


def alike(params: Params, rng: Rng) -> Draw:
    said = str(rng.below(900))
    return Draw({}, (DrawnOption(True, text=said), DrawnOption(False, text=said)))


def raises(params: Params, rng: Rng) -> Draw:
    raise RuntimeError("no such graph")


COUNT = QUESTION_KITS["kmer-count"]


@pytest.mark.parametrize(
    ("draw", "proves", "code", "said"),
    [
        (COUNT.draw, lambda params, draw: "it is 3", "CS0829", "seed 0: it is 3"),
        (two_right, lambda params, draw: None, "CS0829", "seed 0: has 2 right options"),
        (alike, lambda params, draw: None, "CS0829", "seed 0: two options are alike"),
        (raises, lambda params, draw: None, "CS0829", "seed 0: the kit failed (no such graph)"),
        (
            lambda params, rng: Draw({"length": "8", "k": "3"}, 6),
            lambda params, draw: None,
            "CS0830",
            "seeds 0–19 give 1 different question; at least 12 are needed",
        ),
    ],
)
def test_the_check_catches_a_wrong_kit(
    draw: Callable[[Params, Rng], Draw],
    proves: Callable[[Params, Draw], str | None],
    code: str,
    said: str,
) -> None:
    broken = altered(COUNT, draw=draw, proves=proves)
    (finding,) = question_self_test(broken, COUNT.example, "a-question")
    assert (finding.code, finding.message) == (code, said)


@pytest.mark.parametrize(
    ("kit", "params", "path"),
    [
        ("kmer-count", {"length": [8, 20]}, "params.k"),
        ("kmer-count", {"length": [20, 8], "k": [3, 6]}, "params.length"),
        ("kmer-count", {"length": [5, 20], "k": [3, 6]}, "params.k"),
        ("kmer-walk", {"k": 99, "steps": [3, 5]}, "params.k"),
        ("graph-artifact", {"asks": "knot", "k": 3, "length": [8, 10]}, "params.asks"),
        ("graph-artifact", {"asks": "tip", "k": 4, "length": [8, 10]}, "params.length"),
    ],
)
def test_params_that_do_not_fit_are_named(kit: str, params: dict[str, Any], path: str) -> None:
    found = params_findings(QUESTION_KITS[kit], params)
    assert {finding.code for finding in found} == {"CS0828"}
    assert path in {finding.path for finding in found}


def test_every_kit_says_what_it_is_in_whole_sentences() -> None:
    """#592: a description cut by a misplaced parenthesis read as a sentence half said."""
    from code_problems.kit import Kit
    from code_problems.questions.kit import QuestionKit

    said = [(kit.name, kit.about) for kit in QuestionKit.KITS.values()]
    said += [(kit.name, kit.about) for kit in Kit.KITS.values()]
    for name, about in said:
        assert about.strip().endswith((".", ")")), f"{name}: {about!r}"
