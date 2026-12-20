"""One class is all a kind of answer needs (one-representation spec, N1)."""

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Literal, Self

import pytest

from code_schema.answers import Answer, OptionRules, read_answer
from code_schema.problems import Problem
from code_schema.records import Entry, Field
from code_schema.variants import Varied
from code_schema.vocabulary import ANSWER_KINDS
from code_schema.yaml_lines import Lines


def test_every_kind_is_a_class_and_a_varied_one_is_not_a_kind() -> None:
    assert tuple(Answer.KINDS) == ANSWER_KINDS
    assert Varied not in Answer.KINDS.values()


@pytest.fixture
def _registry() -> Iterator[None]:
    kinds = dict(Answer.KINDS)
    yield
    Answer.KINDS.clear()
    Answer.KINDS.update(kinds)


@pytest.mark.usefixtures("_registry")
def test_defining_a_kind_is_enough_to_read_write_and_score_it() -> None:
    @dataclass(frozen=True)
    class Truth(Answer):
        keys = ("holds",)
        says = "true or false"
        holds: bool
        kind: Literal["truth"] = field(default="truth", kw_only=True)  # type: ignore[assignment]

        @classmethod
        def read(cls, entry: Entry, name: str, rules: OptionRules) -> Self | None:
            return cls(bool(entry.mapping["holds"]))

        @property
        def written(self) -> dict[str, object]:
            return {"holds": self.holds}

        def score(self, given: object) -> float:
            return float(given is self.holds)

    problems: list[Problem] = []
    at = Field("try", lines=Lines(), file="node.yaml", problems=problems)
    answer = read_answer(Entry({"kind": "truth", "holds": True}, at), "q")
    assert answer is not None and problems == []
    assert (answer.written, answer.is_right(True), answer.is_right(False)) == (
        {"holds": True},
        True,
        False,
    )
    # The other kinds know its field is not theirs.
    read_answer(Entry({"kind": "order", "steps": ["a", "b", "c"], "holds": True}, at), "q")
    assert [problem.code for problem in problems] == ["CS0337"]
    assert problems[0].message == (
        "the order question q has `holds` — it is answered by its steps in order"
    )
