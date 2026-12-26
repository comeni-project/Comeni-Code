"""Each table is written only by its own app, held at run time (part 10 spec, A6).

The static guard reads imports and names; this one sees every write the test suite makes. It is
partial too, so the honest claim is their union: it checks writes only (INSERT, UPDATE, DELETE and
row locks: `FOR UPDATE OF` the tables it names, a plain `FOR UPDATE` every table the query reads,
a subquery's included, so it may name one Postgres would not lock, never miss one)
against the innermost `code_api` frame, on the test's connection and on any opened while it runs
(a thread's). Reads and joins are the static guard's. A delete
is judged by the model it was asked of: what Django's collector does beneath it (a cascade, a
SET_NULL) is the database keeping its keys. Migrations and test code are not an app writing.
"""

import re
import sys
import traceback
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from types import FrameType
from typing import Any

from django.apps import apps
from django.db import connection
from django.db.backends.signals import connection_created

_WRITTEN = re.compile(r'^\s*(?:INSERT INTO|UPDATE|DELETE FROM)\s+"(\w+)"', re.IGNORECASE)
_LOCKED_OF = re.compile(r'FOR (?:NO KEY )?UPDATE OF ((?:"\w+"(?:,\s*)?)+)', re.IGNORECASE)
_LOCKED = re.compile(r"FOR (?:NO KEY )?UPDATE\b", re.IGNORECASE)
_READ = re.compile(r'(?:FROM|JOIN)\s+"(\w+)"', re.IGNORECASE)


def targets(sql: str) -> list[str]:
    """The tables a statement writes or locks."""
    written = _WRITTEN.search(sql)
    if written:
        return [written.group(1)]
    named = _LOCKED_OF.search(sql)
    if named:
        return re.findall(r'"(\w+)"', named.group(1))
    return _READ.findall(sql) if _LOCKED.search(sql) else []


def tables() -> dict[str, str]:
    """Each of Code's tables and the app that owns it."""
    return {
        model._meta.db_table: model._meta.app_label
        for model in apps.get_models()
        if model.__module__.startswith("code_api.")
    }


def wrong_writer(
    sql: str, files: Sequence[str], owners: dict[str, str], *, origin: str | None = None
) -> str | None:
    """The app that wrote another app's table, or None. `files` is the stack, outermost first;
    `origin` is the table of the model a delete was asked of, when the collector is making it."""
    touched = targets(sql)
    if not touched or any("/migrations/" in file for file in files):
        return None
    if any("django/db/models/deletion.py" in file for file in files):
        if origin is None:
            return None
        touched = [origin]  # the collector's work is judged by what it was asked to delete
    # The innermost frame of Code's or of a test's: a fake a test hands an app writes as the test.
    ours = [file for file in files if "/code_api/" in file or "/tests/" in file]
    if not ours or "/tests/" in ours[-1]:
        return None
    writer = ours[-1].split("/code_api/", 1)[1].split("/", 1)[0]
    for table in touched:
        owner = owners.get(table)
        if owner is not None and owner != writer:
            return f"{writer} wrote {owner}'s table: {sql[:120]}"
    return None


class Guard:
    """A `connection.execute_wrapper` that records every wrong write."""

    def __init__(self) -> None:
        self.owners = tables()
        self.found: list[str] = []

    def __call__(self, execute, sql, params, many, context):  # type: ignore[no-untyped-def]
        # The guard's own frames are no one's writing.
        files = [
            frame.filename for frame in traceback.extract_stack() if frame.filename != __file__
        ]
        said = wrong_writer(sql, files, self.owners, origin=_asked_to_delete())
        if said is not None:
            self.found.append(said)
        return execute(sql, params, many, context)


def _asked_to_delete() -> str | None:
    """The table of the model whose `delete()` is running (a queryset's or a row's), if any: the
    outermost such frame, since a cascade calls the collector again beneath it."""
    frame: FrameType | None = sys._getframe(1)
    found = None
    while frame is not None:
        name, code = frame.f_code.co_filename, frame.f_code.co_name
        held: Any = frame.f_locals.get("self")
        if code == "delete" and name.endswith("django/db/models/query.py"):
            found = held.model._meta.db_table
        elif code == "delete" and name.endswith("django/db/models/base.py"):
            found = type(held)._meta.db_table
        frame = frame.f_back
    return found


@contextmanager
def guarding() -> Iterator[Guard]:
    """A guard on the test's connection and on every connection opened while it runs (a thread's,
    or the test's reopened), once each, and taken off them all when it ends."""
    guard = Guard()
    held: list[Any] = [connection]
    connection.execute_wrappers.append(guard)

    def on_open(sender: object, connection: Any, **_: object) -> None:
        if guard not in connection.execute_wrappers:
            connection.execute_wrappers.append(guard)
            held.append(connection)

    connection_created.connect(on_open)
    try:
        yield guard
    finally:
        connection_created.disconnect(on_open)
        for opened in held:
            while guard in opened.execute_wrappers:
                opened.execute_wrappers.remove(guard)
