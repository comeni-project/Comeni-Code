"""What the Studio drafts API answers (M4.4 spec, M4W.4). Studio sees everything about a node,
answers and the exam pool included: it is the team's, behind `studio(min_role)`."""

import logging
from typing import Any

from ninja import Schema

from code_schema.answers import AnswerKind

log = logging.getLogger(__name__)


class KitMistakeOut(Schema):
    name: str
    says: str


class QuestionKitOut(Schema):
    """A question kit, as the exam builder offers it (M8.6 spec, V6)."""

    name: str
    kind: AnswerKind
    about: str
    slots: list[str]
    params_schema: dict[str, Any]
    example: dict[str, Any]


class ProblemKitOut(Schema):
    """A problem kit as the builder offers it (M6PB.4)."""

    name: str
    rung: int
    about: str
    params_schema: dict[str, Any]  # `schema` would shadow pydantic's own
    mistakes: list[KitMistakeOut]
    example: dict[str, Any]
    sample_dataset: str
    sample_output: str
