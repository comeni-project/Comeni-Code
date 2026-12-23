"""Each table is written only by its own app, held at run time (part 10 spec, A6).

The static guard reads imports and names; this one sees every write the test suite makes. It is
partial too, so the honest claim is their union: it checks writes only (INSERT, UPDATE, DELETE and
row locks) against the innermost `code_api` frame. Reads and joins are the static guard's. Django's
deletion collector (a cascade or SET_NULL is the database keeping its keys), migrations and test
code are exempt: they are not an app writing.
"""

import re
import traceback
from collections.abc import Sequence
from pathlib import Path

from django.apps import apps

_TARGET = re.compile(
    r'^\s*(?:INSERT INTO|UPDATE|DELETE FROM)\s+"(?P<table>\w+)"'
    r'|FOR (?:NO KEY )?UPDATE OF "(?P<locked>\w+)"',
    re.IGNORECASE,
)
_CODE_API = f"{Path('code_api')}{Path('/').as_posix()}"


def tables() -> dict[str, str]:
    """Each of Code's tables and the app that owns it."""
    return {
        model._meta.db_table: model._meta.app_label
        for model in apps.get_models()
        if model.__module__.startswith("code_api.")
    }


def wrong_writer(sql: str, files: Sequence[str], owners: dict[str, str]) -> str | None:
    """The app that wrote another app's table, or None. `files` is the stack, outermost first."""
    found = _TARGET.search(sql)
    if found is None:
        return None
    owner = owners.get(found.group("table") or found.group("locked") or "")
    if owner is None:
        return None
    if any("django/db/models/deletion.py" in file or "/migrations/" in file for file in files):
        return None
    # The innermost frame of Code's or of a test's: a fake a test hands an app writes as the test.
    ours = [file for file in files if "/code_api/" in file or "/tests/" in file]
    if not ours or "/tests/" in ours[-1]:
        return None
    writer = ours[-1].split("/code_api/", 1)[1].split("/", 1)[0]
    return None if writer == owner else f"{writer} wrote {owner}'s table: {sql[:120]}"


class Guard:
    """A `connection.execute_wrapper` that records every wrong write."""

    def __init__(self) -> None:
        self.owners = tables()
        self.found: list[str] = []

    def __call__(self, execute, sql, params, many, context):  # type: ignore[no-untyped-def]
        files = [frame.filename for frame in traceback.extract_stack()]
        said = wrong_writer(sql, files, self.owners)
        if said is not None:
            self.found.append(said)
        return execute(sql, params, many, context)
