"""What each answer kind decides for itself (part 2 of the second audit, spec K1): its builder
rules, how its question places it, and what a reviewer sees before answering."""

from dataclasses import fields

import pytest

from code_schema.answers import (
    Answer,
    ChoiceAnswer,
    FigureAnswer,
    NeedsItsFigure,
    NumberAnswer,
    Option,
    OrderAnswer,
    SequenceAnswer,
)
from code_schema.exam import parse_exam
from code_schema.question_rules import QUESTION_RULES, question_checks

ONE_OF_EACH: list[Answer] = [
    ChoiceAnswer(
        (Option("A", right=True), Option("B", misconception="m"), Option("C", plain=True))
    ),
    NumberAnswer(7, unit="bp", tolerance=1),
    SequenceAnswer("ACGT", accept=("acgt",), exact=True),
    OrderAnswer(("one", "two", "Three")),
    FigureAnswer(figure="graph", accept=(("ACG", "CGT"),)),
]


def test_every_kind_decides_its_hooks() -> None:
    assert {type(answer).__name__ for answer in ONE_OF_EACH} == {
        kind.__name__ for kind in Answer.KINDS.values()
    }


@pytest.mark.parametrize("answer", ONE_OF_EACH, ids=lambda a: a.kind)
def test_hidden_keeps_the_shape_and_blanks_the_key(answer: Answer) -> None:
    hidden = answer.hidden()
    assert type(hidden) is type(answer)
    assert [f.name for f in fields(hidden)] == [f.name for f in fields(answer)]
    assert hidden.kind == answer.kind
    assert hidden != answer or isinstance(answer, FigureAnswer)  # a figure's key is not compared


def test_a_hidden_choice_marks_no_option_right() -> None:
    hidden = ONE_OF_EACH[0].hidden()
    assert isinstance(hidden, ChoiceAnswer)
    assert [o.text for o in hidden.options] == ["A", "B", "C"]
    assert not any(o.right or o.misconception or o.plain for o in hidden.options)


def test_a_hidden_order_is_not_the_order_it_is_answered_in() -> None:
    hidden = OrderAnswer(("one", "two", "Three")).hidden()
    assert hidden.steps == ("one", "Three", "two")


def test_a_figure_answer_is_placed_by_the_one_figure_its_question_shows() -> None:
    answer = FigureAnswer(figure="")
    assert answer.placed(["graph"]).figure == "graph"
    for shown in ([], ["a", "b"]):
        with pytest.raises(NeedsItsFigure):
            answer.placed(shown)
    choice = ONE_OF_EACH[0]
    assert choice.placed([]) is choice and choice.placed(["a", "b"]) is choice


POOL = """exam:
  - id: many
    title: How many?
    kind: number
    stem: |
      How many k-mers does ACGTA hold?
    answer: 3
    rationale: A read of five holds three.
"""


def test_the_stem_rule_names_every_kind_of_block_a_stem_may_hold() -> None:
    """The second audit: the stem rule lacked the codes of formulas and images."""
    (stem,) = [rule for rule in QUESTION_RULES if rule.says.startswith("The stem")]
    assert {"CS0419", "CS0425", "CS0426", "CS0427"} <= stem.codes


def test_a_questions_checks_are_every_questions_then_its_kinds() -> None:
    (question,), _ = parse_exam(POOL, file="exam.yaml", around=None)
    says = [check.says for check in question_checks(question, [])]
    assert says == [rule.says for rule in (*QUESTION_RULES, *NumberAnswer.rules)]
    assert all(check.passed for check in question_checks(question, []))
