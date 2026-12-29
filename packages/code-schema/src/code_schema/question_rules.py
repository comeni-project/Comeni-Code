"""The rules one exam question is checked by, as the builder lists them (M4.8d spec, M4P.4).

Every question has the rules here, and its answer adds its kind's own (`Answer.rules`): each names
the diagnostic codes that break it; a problem found in the question (`Problem.question`, M4P.2) with
one of those codes fails it, and its message is the detail. A saved question holds only
warnings, so on one an item fails only on a warning.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from code_schema.answers import Rule
from code_schema.exam import ExamQuestion
from code_schema.problems import Problem


@dataclass(frozen=True)
class RuleCheck:
    says: str
    passed: bool
    detail: str


# What every question is checked by; its answer adds its kind's (`Answer.rules`), and a varied
# question its kit's.
QUESTION_RULES = (
    Rule("A title and a stem", frozenset({"CS0815", "CS0816", "CS0823"})),
    Rule(
        "The stem holds only text, sequences, formulas, images and figures",
        frozenset({"CS0817", "CS0416", "CS0417", "CS0418", "CS0419", "CS0425", "CS0426", "CS0427"}),
    ),
    Rule("Level within one step of the node's", frozenset({"CS0814"})),
    Rule("No hints", frozenset({"CS0807"})),
    Rule("No value left in double braces", frozenset({"CS0831"})),
    Rule("A rationale", frozenset({"CS0320"})),
)


def question_checks(question: ExamQuestion, problems: Sequence[Problem]) -> list[RuleCheck]:
    """Every question's rules, then its answer's, each failed by a problem found in it."""
    own = [problem for problem in problems if problem.question == question.id]
    checks = []
    for rule in (*QUESTION_RULES, *question.answer.rules):
        broken = [problem for problem in own if problem.code in rule.codes]
        checks.append(RuleCheck(rule.says, not broken, "; ".join(p.message for p in broken)))
    return checks
