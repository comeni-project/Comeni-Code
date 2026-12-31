"""Filling a database beside the live one, and naming it as live (self-hosting part 8, B7). Nothing
here touches the live database, so the site runs until the last step, and whole if there is none."""

import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

from django.conf import settings
from django.db import DatabaseError, connections

from code_api.backups import _restic
from code_api.backups._restic import Copy
from code_api.config import volume
from code_api.config.env import for_a_program

# Postgres' own log may grow by 1 GB while a copy is poured in, and a full disk stops the live site.
SPARE = 2 * 1000**3


class CannotRestore(Exception):
    pass


@dataclass(frozen=True)
class Stands:
    """What a person needs to tell two databases apart."""

    people: int
    newest_answer: datetime | None

    def __str__(self) -> str:
        answer = self.newest_answer
        last = f"the newest answer is of {answer:%-d %B %Y, %H:%M} UTC" if answer else "no answers"
        return f"{self.people} people, {last}"


def folder() -> Path:
    found: Path | None = settings.CODE_SECRETS_DIR
    if found is None:
        raise CannotRestore("this is not a site installed from a release")
    return found


def beside(name: str) -> str:
    """The connection to another database of this Postgres, by the name it is then known by."""
    if name not in connections.databases:
        connections.databases[name] = settings.DATABASES["default"] | {"NAME": name}
    return name


def stands(name: str | None = None) -> Stands | None:
    """None when it holds no site: a new one, before its first start."""
    using = "default" if name is None else beside(name)
    try:
        with connections[using].cursor() as cursor:
            cursor.execute("SELECT count(*) FROM accounts_user WHERE deleted_at IS NULL")
            people = cursor.fetchone()
            cursor.execute("SELECT max(received_at) FROM learning_evidence")
            newest = cursor.fetchone()
    except DatabaseError:
        return None
    finally:
        if name is not None:
            connections[using].close()  # it may be dropped next
    assert people is not None and newest is not None
    return Stands(people[0], newest[0])


def _postgres(sql: str) -> list[tuple[Any, ...]]:
    """Asked from the database every Postgres has: one cannot be dropped from within itself."""
    with connections[beside("postgres")].cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall() if cursor.description else []


def _databases() -> set[str]:
    named = _postgres("SELECT datname FROM pg_database WHERE datname ~ '^code(_[0-9]+)?$'")
    return {name for (name,) in named}


def drop(name: str) -> None:
    _postgres(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


def drop_leftovers() -> None:
    """Those neither live nor gone back to: of a restore that failed or was killed."""
    closed = volume.closed(folder())
    keep = {volume.read(folder(), "database"), closed.before if closed else ""}
    for name in _databases() - keep:
        drop(name)


def refuse_early(copy: Copy, data: Path) -> None:
    """What can be known before anything is written."""
    if settings.CODE_RELEASE and copy.release > settings.CODE_RELEASE:
        raise CannotRestore(
            f"The copy was made by release {copy.release} and this is release "
            f"{settings.CODE_RELEASE}: install release {copy.release} or newer first."
        )
    disk = os.statvfs(data)
    free, needed = disk.f_bavail * disk.f_frsize, copy.size + SPARE
    if free < needed:
        raise CannotRestore(
            f"The disk has {free / 1e9:.1f} GB free, and this needs {needed / 1e9:.1f} GB."
        )


def fill(copy: Copy, key: str | None) -> str:
    """The copy in a database of its own, brought to this release; its name. None is left behind
    when that fails."""
    taken = _databases()
    name = next(f"code_{n}" for n in range(2, 10_000) if f"code_{n}" not in taken)
    _postgres(f'CREATE DATABASE "{name}"')
    try:
        whole = ["--no-owner", "--single-transaction", "--exit-on-error", "-d", name]
        _restic.pour(copy.id, whole, key=key, limit=None)
        _migrate(name)
    except BaseException:
        drop(name)
        raise
    return name


def _migrate(name: str) -> None:
    held = settings.DATABASES["default"]
    who = f"{quote(held['USER'], safe='')}:{quote(held['PASSWORD'], safe='')}"
    url = f"postgresql://{who}@{held['HOST']}:{held['PORT'] or 5432}/{name}"
    done = subprocess.run(
        [sys.executable, "-m", "django", "migrate", "--noinput"],
        env=for_a_program(CODE_DATABASE_URL=url),
        capture_output=True,
        text=True,
    )
    if done.returncode:
        raise CannotRestore(
            f"The copy could not be brought to this release:\n{done.stderr[-2000:]}"
        )
