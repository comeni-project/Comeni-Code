"""How the API refuses: one base class, one body, one handler.

A refusal is raised where it is found, as a `DomainError`. Its class holds its diagnostic code, its
HTTP status and its sentence, so a rule is worded once whoever asks, and a route never builds an
error answer. Raised inside a transaction, it also undoes what the step had written.
"""

import json
from collections.abc import Sequence
from typing import ClassVar

from django.db import DataError
from django.http import HttpRequest, HttpResponse
from ninja import NinjaAPI, Schema
from ninja.errors import ValidationError
from pydantic import ValidationError as PydanticError

from code_api.codec import read
from code_schema import Problem


class ProblemOut(Schema):
    """One problem, as `code-schema validate` reports it; `text` is its printed line."""

    file: str
    line: int | None
    field: str | None
    code: str
    message: str
    text: str
    question: str | None = None  # the question it was found in (M4P.2)

    @staticmethod
    def of(problem: Problem) -> ProblemOut:
        return ProblemOut(
            file=problem.file,
            line=problem.line,
            field=problem.field,
            code=problem.code,
            message=problem.message,
            text=str(problem),
            question=problem.question,
        )


class ItemOut(Schema):
    """One of the checklist's rules, and whether it passes."""

    rule: str
    passed: bool
    detail: str


class Message(Schema):
    """Every error answer: the sentence a person reads and its diagnostic code (spec M4D.4), then
    the problems a save's files would have (M4W.3) and the checklist's items (M4R.6), if any."""

    detail: str
    code: str
    problems: list[ProblemOut] = []
    items: list[ItemOut] = []


class DomainError(Exception):
    """A refusal. A subclass gives its code, its status and what it says; one whose sentence names
    something builds it in its own `__init__`."""

    code: str
    status: int = 409
    says: ClassVar[str] = ""
    items: Sequence[ItemOut] = ()  # the checklist's, where one fails

    def __init__(self, detail: str = "", *, problems: Sequence[Problem] = ()) -> None:
        self.detail = detail or self.says
        self.problems = list(problems)
        super().__init__(self.detail)

    def body(self) -> Message:
        return Message(
            detail=self.detail,
            code=self.code,
            problems=[ProblemOut.of(problem) for problem in self.problems],
            items=list(self.items),
        )


def sentence(said: object) -> str:
    """A message a pure package worded without a capital or a full stop, as a sentence."""
    text = str(said)
    return f"{text[:1].upper()}{text[1:]}."


class Unreadable(DomainError):
    """A request's body that is not what the route takes, named by its first wrong field."""

    code, status = "CA0013", 422

    @staticmethod
    def of(error: ValidationError) -> Unreadable:
        first = error.errors[0] if error.errors else {}
        where = ".".join(str(part) for part in first.get("loc", ())[2:]) or "the body"
        return Unreadable(f"{where}: {first.get('msg', 'not what this route takes')}.")

    @staticmethod
    def read[T](kind: type[T], text: str) -> T:
        """`text`, JSON a route takes in a form field, as a `kind`; refused as a body is."""
        try:
            return read(kind, json.loads(text))
        except PydanticError as wrong:
            [first, *_] = wrong.errors()
            where = ".".join(str(part) for part in first["loc"]) or "the body"
            raise Unreadable(f"{where}: {first['msg']}.") from None
        except ValueError as wrong:  # not JSON
            raise Unreadable(f"the body is not JSON: {wrong}.") from None


def install_refusals(api: NinjaAPI) -> None:
    """Every `DomainError` raised under `api`, as its status and its body, empty lists left out."""

    def refuse(request: HttpRequest, error: DomainError | type[DomainError]) -> HttpResponse:
        assert isinstance(error, DomainError)  # Ninja types a handler for either
        body = error.body().model_dump(mode="json", exclude_defaults=True)
        return api.create_response(request, body, status=error.status)

    def unreadable(
        request: HttpRequest, error: ValidationError | type[ValidationError]
    ) -> HttpResponse:
        assert isinstance(error, ValidationError)  # Ninja types a handler for either
        return refuse(request, Unreadable.of(error))

    def unkept(request: HttpRequest, error: DataError | type[DataError]) -> HttpResponse:
        """Postgres keeps every character but NUL, which no one types and any text may hold."""
        if "NUL" not in str(error):
            raise error
        return refuse(request, Unreadable("the text holds a NUL character, which cannot be kept."))

    api.add_exception_handler(DataError, unkept)
    api.add_exception_handler(DomainError, refuse)
    api.add_exception_handler(ValidationError, unreadable)


class RequestError(DomainError):
    """A refused step on a request or a connecting text (M7): no state or decision is committed.
    Shared ground, as the code is: requests and tracks both refuse with it (part 10 spec, A4)."""

    code = "CA0600"
