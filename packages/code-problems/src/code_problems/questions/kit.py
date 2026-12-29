"""What a question kit is (M8.6 spec, V1): a Strategy that draws one exam question's values from a
seed and computes its answer. The author writes the words around the values; the kit writes none
but a drawn figure's alt text."""

from abc import abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
from typing import ClassVar

from code_problems.registered import Params, Registered
from code_problems.registered import schema_of as schema_of
from code_problems.rng import Rng


@dataclass(frozen=True)
class DrawnFigure:
    component: str
    alt: str
    data: Mapping[str, object]


@dataclass(frozen=True)
class DrawnOption:
    right: bool
    text: str = ""
    figure: DrawnFigure | None = None


@dataclass(frozen=True)
class Draw:
    values: Mapping[str, str]  # what each slot reads; the answer is a slot of its own
    answer: int | str | tuple[DrawnOption, ...]


class QuestionKit(Registered):
    """One kit: what an exam question's `variants` names, registered as it is defined."""

    KITS: ClassVar[dict[str, QuestionKit]] = {}

    kind: ClassVar[str]  # the kind of question it answers
    slots: ClassVar[tuple[str, ...]]
    needs: ClassVar[tuple[str, ...]]  # the slots a stem must say, or every seed would ask the same
    example: ClassVar[Mapping[str, object]]  # params a new question starts from

    @abstractmethod
    def draw(self, params: Params, rng: Rng) -> Draw: ...

    @abstractmethod
    def proves(self, params: Params, drawn: Draw) -> str | None:
        """Why a draw's answer is wrong, worked out again from what the learner is shown; None if
        right."""


def whole(params: Params, key: str) -> int:
    value = params[key]
    assert isinstance(value, int)
    return value


def span(params: Params, key: str) -> tuple[int, int]:
    value = params[key]
    assert isinstance(value, list | tuple)
    return int(value[0]), int(value[1])


def within(rng: Rng, low: int, high: int) -> int:
    """A draw from `low` to `high`, both included."""
    return low + rng.below(high - low + 1)


def span_rules(params: Params, *keys: str) -> list[tuple[str, str]]:
    return [
        (f"params.{key}", "the smallest comes first")
        for key in keys
        if span(params, key)[0] > span(params, key)[1]
    ]
