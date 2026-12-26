"""`graph-artifact` (M8.6 spec, V2): four small de Bruijn graphs, one with a bubble, one with a
tip, one clean and one with a repeat; the answer is the one asked for.

What a graph shows is decided by `shown`, from the runs `graph-artifacts` finds in any reads, never
from what was meant to be drawn: a graph that came out otherwise is drawn again, and the self-test
asks the same of the finished question.
"""

from collections.abc import Callable, Mapping

from code_figures import FigureKit
from code_problems.kit import Params
from code_problems.questions.kit import (
    Draw,
    DrawnFigure,
    DrawnOption,
    QuestionKit,
    schema_of,
    span,
    span_rules,
    whole,
    within,
)
from code_problems.reads import DNA
from code_problems.rng import Rng

NAME = "graph-artifact"
SHAPES = ("bubble", "tip", "clean", "repeat")
TRIES = 500


def _computed(data: Mapping[str, object]) -> tuple[list[str], list[list[str]], list[str]]:
    computed = FigureKit.KITS["graph-artifacts"].derive(data)
    kmers, edges, runs = computed["kmers"], computed["edges"], computed["artifacts"]
    assert isinstance(kmers, list) and isinstance(edges, list) and isinstance(runs, list)
    return kmers, edges, [str(run["kind"]) for run in runs]


def shown(data: Mapping[str, object]) -> str | None:
    """The one thing a graph shows, or None when it shows two, or something else."""
    kmers, edges, runs = _computed(data)
    # A path has one arrow fewer than k-mers; a bubble closes one ring; any more is a repeat too.
    extra = len(edges) - len(kmers) + 1
    match runs:
        case []:
            return "clean" if extra == 0 else "repeat"
        case ["bubble"]:
            return "bubble" if extra == 1 else None
        case ["tip"]:
            return "tip" if extra == 0 else None
    return None


def _data(reads: list[str], k: int) -> dict[str, object]:
    return {"reads": [{"sequence": read} for read in reads], "k": k, "marks": "hidden"}


def _wrong(rng: Rng, true: str, at: int) -> str:
    return true[:at] + rng.choice([base for base in DNA if base != true[at]]) + true[at + 1 :]


def _bubble(rng: Rng, length: int, k: int) -> list[str]:
    true = rng.letters(length)
    return [true, true, _wrong(rng, true, within(rng, k, length - k - 1))]


def _tip(rng: Rng, length: int, k: int) -> list[str]:
    true = rng.letters(length)
    return [true, true, _wrong(rng, true, within(rng, length - k, length - 2))]


def _clean(rng: Rng, length: int, k: int) -> list[str]:
    return [rng.letters(length)] * 2


def _repeat(rng: Rng, length: int, k: int) -> list[str]:
    # One letter, a ring walked once and back to its first k-mer, and one letter out of it.
    ring = rng.letters(length - k - 2)
    around = (ring * (k + 2))[: len(ring) + k]
    return [rng.letters(1) + around + rng.letters(1)] * 2


_MAKERS: Mapping[str, Callable[[Rng, int, int], list[str]]] = {
    "bubble": _bubble,
    "tip": _tip,
    "clean": _clean,
    "repeat": _repeat,
}


def _figure(rng: Rng, shape: str, length: int, k: int) -> DrawnFigure:
    for _ in range(TRIES):
        data = _data(_MAKERS[shape](rng, length, k), k)
        if shown(data) == shape:
            _, edges, _ = _computed(data)
            # What a sighted learner has: the arrows. Naming what they make would be the answer.
            alt = "A graph of k-mers with arrows " + ", ".join(f"{a} to {b}" for a, b in edges)
            return DrawnFigure("graph-artifacts", f"{alt}.", data)
    raise ValueError(f"no {shape} of {length} letters with k = {k}")


class GraphArtifactQuestion(QuestionKit):
    name = NAME
    kind = "choice"
    about = (
        "Four graphs: an error mid-read (bubble), an error near an end (tip), no error (clean), "
        "and a repeat, which holds no error either."
    )
    slots = ("k",)
    needs = ()
    schema = schema_of(NAME)
    example = {"asks": "bubble", "k": 3, "length": [7, 10]}

    def rules(self, params: Params) -> list[tuple[str, str]]:
        found = span_rules(params, "length")
        k = whole(params, "k")
        if not found and span(params, "length")[0] < 2 * k + 1:
            found.append(("params.length", f"must be at least {2 * k + 1} for an error mid-read"))
        return found

    def draw(self, params: Params, rng: Rng) -> Draw:
        k, length = whole(params, "k"), within(rng, *span(params, "length"))
        shapes = list(SHAPES)
        for at in range(len(shapes) - 1, 0, -1):
            other = rng.below(at + 1)
            shapes[at], shapes[other] = shapes[other], shapes[at]
        options = tuple(
            DrawnOption(shape == params["asks"], figure=_figure(rng, shape, length, k))
            for shape in shapes
        )
        return Draw({"k": str(k)}, options)

    def proves(self, params: Params, drawn: Draw) -> str | None:
        assert isinstance(drawn.answer, tuple)
        for at, option in enumerate(drawn.answer, start=1):
            assert option.figure is not None
            found = shown(option.figure.data)
            if (found == params["asks"]) != option.right:
                return f"option {at} shows {found or 'no one thing'}"
        return None
