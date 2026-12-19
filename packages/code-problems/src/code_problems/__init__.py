"""Comeni Code's problem kits (M6.7 spec, M6PR.1). Pure: no web framework, HTTP client or model
library. A problem names a kit and fills its params; the kit generates a learner's dataset from a
seed, solves it, and checks an answer, naming the mistakes it recognises. A question kit draws one
exam question the same way (M8.6 spec, V1)."""

from code_problems.kit import Case, Dataset, Kit, Verdict
from code_problems.questions import (
    QUESTION_CODES,
    QUESTION_KITS,
    Draw,
    QuestionKit,
    params_findings,
    question_self_test,
)
from code_problems.registry import KITS
from code_problems.rng import Rng, named
from code_problems.self_test import CODES, SelfTest, self_test

__all__ = [
    "CODES",
    "KITS",
    "QUESTION_CODES",
    "QUESTION_KITS",
    "Case",
    "Dataset",
    "Draw",
    "Kit",
    "QuestionKit",
    "Rng",
    "SelfTest",
    "Verdict",
    "named",
    "params_findings",
    "question_self_test",
    "self_test",
]
