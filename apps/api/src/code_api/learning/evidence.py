"""Storing and reading an account's evidence (M8.2 D4). The server reads only an entry's `id`:
whatever else a browser wrote is kept and handed back, since an older server that refused a newer
answer would lose it (self-hosting part 2, A4)."""

import json
import re
from typing import Any, NamedTuple
from uuid import UUID

from django.db import transaction
from django.db.models import Aggregate, TextField

from code_api.accounts.services import User, hold
from code_api.errors import DomainError
from code_api.learning.models import Evidence

BATCH = 100  # entries a batch may hold
PAGE = 1000  # entries a read hands back
ENTRY_BYTES = 16 * 1024  # far past the longest entry the browser writes

# With its hyphens, as `crypto.randomUUID` writes it: both sides read it as one number.
_ID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.IGNORECASE)


class Refused(DomainError):
    """A batch that is not stored, and why. Our own browser never writes one."""

    code, status = "CA0115", 422

    def __init__(self, why: str) -> None:
        super().__init__(f"Nothing was kept: {why}.")


class TooManyBatches(DomainError):
    code, status = "CA0116", 429
    says = "Too many batches; try again in a minute."


class AnotherAccount(DomainError):
    """The browser names an account that is not the one signed in: another tab changed who is."""

    code, status = "CA0117", 409
    says = "Someone else is signed in now; nothing was kept or read."


class Given(NamedTuple):
    id: UUID
    text: str


def _given(item: object) -> Given:
    identity = item.get("id") if isinstance(item, dict) else None
    if not isinstance(identity, str) or _ID.fullmatch(identity) is None:
        raise ValueError("it is not an object with a UUID for its id")
    text = json.dumps(item, separators=(",", ":"), allow_nan=False)
    if len(text) > ENTRY_BYTES:
        raise ValueError(f"it is over {ENTRY_BYTES} bytes")
    return Given(UUID(identity), text)


def read(raw: list[Any]) -> list[Given]:
    """The batch's entries; the first that is none refuses all."""
    if len(raw) > BATCH:
        raise Refused(f"a batch holds at most {BATCH} entries; this one holds {len(raw)}")
    entries: list[Given] = []
    for index, item in enumerate(raw):
        try:
            entries.append(_given(item))
        except ValueError as wrong:
            raise Refused(f"entry {index} is not evidence: {wrong}") from wrong
    return entries


def store(user: User, entries: list[Given]) -> None:
    """Keep the entries not held yet, unless the account was deleted meanwhile."""
    rows = [Evidence(user=user, client_id=entry.id, payload=entry.text) for entry in entries]
    with transaction.atomic():
        hold(user)
        Evidence.objects.bulk_create(rows, ignore_conflicts=True)


class _Combined(Aggregate):
    """Every id as 128 bits, combined with exclusive or; None of no rows."""

    template = "bit_xor(('x' || replace(%(expressions)s::text, '-', ''))::bit(128))::text"
    output_field = TextField()


def fingerprint(user: User) -> str:
    """What the account's log holds, in 32 hex digits (A1): the browser works out its own, and the
    two hold the same answers when they are equal. tests/fixtures/evidence-fingerprints.json."""
    bits = Evidence.objects.filter(user=user).aggregate(all=_Combined("client_id"))["all"]
    return f"{int(bits or '0', 2):032x}"


class Page(NamedTuple):
    entries: list[dict[str, Any]]
    seen: int  # the seq to ask after next
    more: bool


def after(user: User, seq: int, limit: int = PAGE) -> Page:
    """The entries newer than `seq`, in order."""
    rows = list(Evidence.objects.filter(user=user, seq__gt=seq).order_by("seq")[: limit + 1])
    page = rows[:limit]
    return Page([as_entry(row) for row in page], page[-1].seq if page else seq, len(rows) > limit)


def as_entry(row: Evidence) -> dict[str, Any]:
    """The entry as the browser wrote it."""
    entry: dict[str, Any] = json.loads(row.payload)
    return entry
