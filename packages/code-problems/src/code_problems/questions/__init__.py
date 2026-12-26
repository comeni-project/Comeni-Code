"""Question kits (M8.6 spec, V1): an exam question's values drawn from a seed and its answer
computed. Adding one is a reviewed change: a module beside these, its schema, and an entry here."""

from collections.abc import Mapping

from code_problems.questions import graph_artifact, kmer_count, kmer_walk  # noqa: F401
from code_problems.questions.kit import Draw, DrawnFigure, DrawnOption, QuestionKit
from code_problems.questions.self_test import QUESTION_CODES, params_findings, question_self_test

# Each kit registers itself as its module is read (part 8 spec, K4).
QUESTION_KITS: Mapping[str, QuestionKit] = QuestionKit.KITS

__all__ = [
    "QUESTION_CODES",
    "QUESTION_KITS",
    "Draw",
    "DrawnFigure",
    "DrawnOption",
    "QuestionKit",
    "params_findings",
    "question_self_test",
]
