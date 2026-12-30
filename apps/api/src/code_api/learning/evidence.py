"""Storing and reading an account's evidence (M8.2 D4). The server derives nothing from it."""

from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from django.db import transaction
from django.db.models import Max
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
)

from code_api.accounts.services import User
from code_api.errors import DomainError, Message
from code_api.learning.models import Evidence
from code_api.learning.schemas import EvidenceRefusedOut

BATCH = 100  # entries a batch may hold
PAGE = 1000  # entries a read hands back

Name = Annotated[str, Field(min_length=1, max_length=200)]


def moment(at: str) -> datetime:
    """When an entry says it happened. A time with no zone could be anyone's, so it is refused."""
    try:
        when = datetime.fromisoformat(at)
        if when.tzinfo is None:
            raise ValueError("a time needs its zone")
        return when.astimezone(UTC)
    except OverflowError:
        raise ValueError("a time outside the calendar") from None


def _a_time(at: str) -> str:
    moment(at)
    return at


# Kept as the browser wrote it: it orders its log by this text (#620). Any date is taken, since a
# wrong clock is no reason to lose an answer (#615).
At = Annotated[str, Field(max_length=40), AfterValidator(_a_time)]


class _Entry(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    id: UUID
    at: At
    node: Name


class _V1(_Entry):
    v: Literal[1]


class AnswerIn(_V1):
    kind: Literal["answer"]
    check: Name
    right: bool
    hints: Annotated[int, Field(ge=0, le=20)]
    misconception: Annotated[str, Field(max_length=200)] | None
    step_back: Name | None = Field(alias="stepBack")


class ShownIn(_V1):
    kind: Literal["shown"]
    check: Name


class KnownIn(_V1):
    kind: Literal["known"]
    source: Literal["checks", "own-word", "placement", "self-test"]


class ForgottenIn(_V1):
    kind: Literal["forgotten"]


class UnsureIn(_Entry):
    """*I don't know*, said to an exam question: a kind added later, so a later v (M8.3 P4)."""

    v: Literal[2]
    kind: Literal["unsure"]
    check: Name


class TestedIn(_Entry):
    """What a self-test showed of one topic (M8.7 spec, S5)."""

    v: Literal[3]
    kind: Literal["tested"]
    result: Literal["solid", "shaky", "not-yet"]


class RouteIn(_Entry):
    """A route opened, or taken off a learner's Home (M8.8 spec, H4); `node` is its first goal."""

    v: Literal[4]
    kind: Literal["route"]
    goals: Annotated[list[Name], Field(min_length=1, max_length=10)]
    open: bool


EntryIn = Annotated[
    AnswerIn | ShownIn | KnownIn | ForgottenIn | UnsureIn | TestedIn | RouteIn,
    Field(discriminator="kind"),
]
_ENTRY: TypeAdapter[EntryIn] = TypeAdapter(EntryIn)


class Refused(DomainError):
    """A batch that is not stored, why, and the entry it names, if one."""

    code, status = "CA0115", 422

    def __init__(self, why: str, entry: int | None = None) -> None:
        super().__init__(f"Nothing was kept: {why}.")
        self.entry = entry

    def body(self) -> Message:
        return EvidenceRefusedOut(detail=self.detail, code=self.code, entry=self.entry)


class TooManyBatches(DomainError):
    code, status = "CA0116", 429
    says = "Too many batches; try again in a minute."


class AnotherAccount(DomainError):
    """The browser names an account that is not the one signed in: another tab changed who is."""

    code, status = "CA0117", 409
    says = "Someone else is signed in now; nothing was kept or read."


def read(raw: list[Any]) -> list[EntryIn]:
    """The batch's entries, each checked by its version and kind; the first bad one refuses all."""
    if len(raw) > BATCH:
        raise Refused(f"a batch holds at most {BATCH} entries; this one holds {len(raw)}")
    entries: list[EntryIn] = []
    for index, item in enumerate(raw):
        try:
            entry = _ENTRY.validate_python(item)
        except ValidationError as wrong:
            first = wrong.errors()[0]
            where = ".".join(str(part) for part in first["loc"])
            sentence = f"entry {index} is not evidence: {where}: {first['msg']}"
            raise Refused(sentence, index) from wrong
        entries.append(entry)
    return entries


def store(user: User, entries: list[EntryIn]) -> int | None:
    """Keep the entries not held yet; the account's highest seq after."""
    rows = [
        Evidence(
            user=user,
            client_id=entry.id,
            at=moment(entry.at),
            node=entry.node,
            kind=entry.kind,
            payload=entry.model_dump(mode="json", by_alias=True),
        )
        for entry in entries
    ]
    with transaction.atomic():
        Evidence.objects.bulk_create(rows, ignore_conflicts=True)
    return highest(user)


def highest(user: User) -> int | None:
    """The account's highest seq, or None when it holds none."""
    found: int | None = Evidence.objects.filter(user=user).aggregate(top=Max("seq"))["top"]
    return found


def after(user: User, seq: int, limit: int = PAGE) -> tuple[list[dict[str, Any]], int | None]:
    """The entries newer than `seq`, in order, and the seq to ask after next when more remain."""
    rows = list(Evidence.objects.filter(user=user, seq__gt=seq).order_by("seq")[: limit + 1])
    more = len(rows) > limit
    page = rows[:limit]
    return [as_entry(row) for row in page], (page[-1].seq if more else None)


def as_entry(row: Evidence) -> dict[str, Any]:
    """The entry as the browser wrote it."""
    payload: dict[str, Any] = row.payload
    return payload
