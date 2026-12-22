"""What a problem kit is (M6.7 spec, M6PR.1): a Strategy that costs its params before anything
runs, generates a learner's dataset, solves it, checks a given answer and names the mistakes it
recognises, each of which it can also make on purpose, for the self-test."""

from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, ClassVar

from code_problems.rng import Rng

Params = Mapping[str, object]


@dataclass(frozen=True)
class Dataset:
    text: str
    name: str  # what a learner's download is called: <kit>-<seed>.txt
    size: int  # lines


@dataclass(frozen=True)
class Case:
    """A dataset and its answer: what a checker and a mistake maker see (M6PR.1)."""

    params: Params
    dataset: Dataset
    answer: str


@dataclass(frozen=True)
class Verdict:
    right: bool
    mistakes: tuple[str, ...]  # the names the kit declares, in its order
    said: str  # one sentence, counts not answers


class Kit(ABC):
    """One kit: what a problem file names, registered as it is defined."""

    KITS: ClassVar[dict[str, Kit]] = {}

    name: ClassVar[str]
    rung: ClassVar[int]
    schema: ClassVar[Mapping[str, object]]
    max_bytes: ClassVar[int]
    # What the builder shows (M6.8b spec, M6PB.4): one line on the kit, one per mistake, and an
    # example a new problem starts from (its params and its sample, which pass the self-test).
    about: ClassVar[str]
    says: ClassVar[Mapping[str, str]]
    example: ClassVar[Mapping[str, Mapping[str, object]]]
    # Each mistake it recognises, by name, made on purpose for the self-test.
    mistakes: ClassVar[Mapping[str, Callable[[Case], str]]]

    def __init_subclass__(cls, **rest: Any) -> None:
        super().__init_subclass__(**rest)
        Kit.KITS[cls.name] = cls()

    @abstractmethod
    def rules(self, params: Params) -> list[tuple[str, str]]:
        """(path, message) for what the schema cannot say."""

    @abstractmethod
    def cost(self, params: Params) -> int:
        """The dataset's bytes, worked out before anything runs."""

    @abstractmethod
    def generate(self, params: Params, rng: Rng) -> Dataset: ...

    @abstractmethod
    def solve(self, case: Case) -> str: ...

    @abstractmethod
    def check(self, case: Case, given: str) -> Verdict: ...


def lines_of(text: str) -> list[str]:
    """A given answer read loosely: CRLF, surrounding spaces and blank lines forgiven."""
    return [line.strip() for line in text.splitlines() if line.strip()]
