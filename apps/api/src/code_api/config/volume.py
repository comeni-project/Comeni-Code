"""The files a site's containers share (self-hosting parts 7 and 8): its secrets, which database is
live and whether the site is closed. `prepare`, a restore and `open` write them, one at a time, and
what the programs read is worked out from them in one place, `derive`.

A restore ends in one write. `closed` names the database it closes, so it means nothing until
`database` names the same one; a power cut leaves the site before or the one after."""

import fcntl
import json
import os
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

FIRST = "code"  # the database Postgres makes by itself


@dataclass(frozen=True)
class Closed:
    """A database restored and not yet opened."""

    database: str
    before: str  # the last open one, which `undo` goes back to
    copied_at: str  # when the copy it was filled from was made
    recovery_key: str  # what opens the copies, kept by the site once it opens


@contextmanager
def locked(folder: Path) -> Iterator[None]:
    """One writer at a time: two would each make their own secrets."""
    held = os.open(folder, os.O_RDONLY)
    try:
        fcntl.flock(held, fcntl.LOCK_EX)
        yield
    finally:
        os.close(held)


def read(folder: Path, name: str) -> str:
    return (folder / name).read_text(encoding="utf-8")


def write(folder: Path, name: str, text: str) -> None:
    """The whole text or none of it, whenever the power goes."""
    beside = folder / f".{name}"
    with beside.open("w", encoding="utf-8") as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())
    beside.chmod(0o444)  # Postgres and Redis run as users of their own
    beside.replace(folder / name)
    names = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(names)  # and in this order: `closed` is on the disk before `database`
    finally:
        os.close(names)


def closed(folder: Path) -> Closed | None:
    if not (folder / "closed").exists():
        return None
    kept = Closed(**json.loads(read(folder, "closed")))
    return kept if kept.database == read(folder, "database") else None


def derive(folder: Path) -> None:
    """What the programs read, made each time, so the parts always agree. Closing is written first
    and opening last: between the two, a container that starts finds a site that is closed."""
    postgres, redis = read(folder, "postgres_password"), read(folder, "redis_password")
    shut = closed(folder) is not None
    if shut:
        write(folder, "code_closed", "true")
    database = read(folder, "database")
    write(folder, "code_database_url", f"postgresql://code:{postgres}@postgres:5432/{database}")
    write(folder, "code_redis_url", f"redis://:{redis}@redis:6379/0")
    # A broker holds nothing that must survive a restart.
    write(folder, "redis.conf", f'save ""\nappendonly no\nrequirepass {redis}\n')
    if not shut:
        write(folder, "code_closed", "false")


def switch(folder: Path, to: str, *, copied_at: str, recovery_key: str) -> None:
    """`to` is live, and closed. Restored again before it opened, the site still goes back to the
    last open one."""
    with locked(folder):
        now = closed(folder)
        before = read(folder, "database") if now is None else now.before
        made = Closed(to, before, copied_at, recovery_key)
        write(folder, "closed", json.dumps(asdict(made)))
        write(folder, "database", to)
        derive(folder)


def undo(folder: Path) -> Closed | None:
    """Back to the last open database; returns what was closed, for its database to be dropped."""
    with locked(folder):
        was = closed(folder)
        if was is not None:
            write(folder, "database", was.before)
            derive(folder)
        return was


def reopen(folder: Path) -> Closed | None:
    """The restored site opens, with a new secret key: no link or session made before works."""
    with locked(folder):
        was = closed(folder)
        if was is not None:
            write(folder, "code_secret_key", secrets.token_urlsafe(50))
            write(folder, "code_recovery_key", was.recovery_key)
            (folder / "closed").unlink()
            derive(folder)
        return was
