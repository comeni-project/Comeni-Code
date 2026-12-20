"""The cases the browser's grading runs too (one-representation spec, N5; #563)."""

import json
from pathlib import Path
from typing import Any

import pytest

from code_schema import (
    Answer,
    ChoiceAnswer,
    FigureAnswer,
    NumberAnswer,
    Option,
    OrderAnswer,
    SequenceAnswer,
)
from code_schema.grading import score

FILE = Path(__file__).resolve().parents[1] / "fixtures" / "grading-cases.json"
CASES = json.loads(FILE.read_text(encoding="utf-8"))["cases"]


def answer_of(case: dict[str, Any]) -> Answer:
    match case["kind"]:
        case "number":
            return NumberAnswer(value=case["answer"], tolerance=case.get("tolerance"))
        case "choice":
            return ChoiceAnswer(
                options=tuple(
                    Option(text, right=at == case["right"])
                    for at, text in enumerate(case["options"])
                )
            )
        case "sequence":
            return SequenceAnswer(
                value=case["answer"],
                accept=tuple(case.get("accept", ())),
                exact=case.get("exact", False),
            )
        case "order":
            return OrderAnswer(steps=tuple(case["steps"]))
        case _:
            return FigureAnswer(figure="f", accept=tuple(map(tuple, case["selections"])))


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_graded_as_the_browser_grades(case: dict[str, Any]) -> None:
    assert score(answer_of(case), case["given"]) == pytest.approx(case["score"])
