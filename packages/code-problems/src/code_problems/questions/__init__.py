"""Question kits (M8.6 spec, V1): an exam question's values drawn from a seed and its answer
computed. Adding one is a reviewed change: a module beside these, its schema, and an entry here."""

from collections.abc import Mapping

from code_problems.questions import graph_artifact, kmer_count, kmer_walk
from code_problems.questions.kit import Draw, DrawnFigure, DrawnOption, QuestionKit
from code_problems.questions.self_test import QUESTION_CODES, params_findings, question_self_test

QUESTION_KITS: Mapping[str, QuestionKit] = {
    kit.name: kit for kit in (kmer_count.KIT, kmer_walk.KIT, graph_artifact.KIT)
}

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
