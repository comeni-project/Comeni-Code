"""The files a site's containers share (self-hosting parts 7 to 9): its secrets, which database
belongs to which release, and whether a restored site was opened. `prepare`, a restore, an upgrade
and `open` write them, one at a time.

**A program opens the database of its own release and has no other** (part 9, U1). It is looked up
each time a program starts, by the settings loader, so it holds however the program was started.
During an upgrade there are two entries, and the newer release is closed until the older entry goes.

A restore ends in one write too. `closed` names the database it closes, so it means nothing until
`databases` names the same one; a power cut leaves the site before or the one after."""

import fcntl
import json
import os
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

FIRST = "code"  # the database Postgres makes by itself
DATABASES = "databases"
RESERVE = "comeni-code-reserve"  # room kept in Postgres' volume while a copy is filled (U6)


class NotOurs(Exception):
    """This release has no database here, in words for whoever runs the site."""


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
    beside.unlink(missing_ok=True)  # of a run that was killed, and read-only
    with beside.open("w", encoding="utf-8") as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())
    beside.chmod(0o444)  # Postgres and Redis run as users of their own
    beside.replace(folder / name)
    names = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(names)  # and in this order: `closed` is on the disk before `databases`
    finally:
        os.close(names)


# ── Which database is whose ──────────────────────────────────────────────────────────────────────


def databases(folder: Path) -> dict[int, str]:
    return {int(release): name for release, name in json.loads(read(folder, DATABASES)).items()}


def _name(folder: Path, held: dict[int, str]) -> None:
    write(folder, DATABASES, json.dumps({str(release): held[release] for release in sorted(held)}))


def first(release: int) -> str:
    return json.dumps({str(release): FIRST})


def live(folder: Path, release: int) -> str:
    held = databases(folder)
    if release in held:
        return held[release]
    newest = max(held)
    raise NotOurs(
        f"This site's data is of release {newest}, and this is release {release}. "
        + (
            f"Put release {newest}'s files back, or a newer release's."
            if newest > release
            else "Put the old files back, then: ./site upgrade ARCHIVE"
        )
    )


def upgrading(folder: Path, release: int) -> bool:
    """Whether this release waits to be confirmed: the one before it still has its database."""
    return min(databases(folder)) < release


def arm(folder: Path, release: int, database: str) -> None:
    """A newer release is given its copy; the one that runs keeps its own."""
    with locked(folder):
        _name(folder, databases(folder) | {release: database})


def confirm(folder: Path, release: int) -> None:
    """This release's database is the site's, and no other's is."""
    with locked(folder):
        _name(folder, {release: live(folder, release)})


def forget_newer(folder: Path, release: int) -> None:
    """An older release runs again, so a newer one's copy is out of date from here on. The caller
    holds the lock."""
    held = databases(folder)
    kept = {one: name for one, name in held.items() if one <= release}
    if release in held and kept != held:
        _name(folder, kept)


def named(folder: Path) -> set[str]:
    """Every database that is still some release's, or gone back to."""
    shut = _closed(folder)
    held = set(databases(folder).values())
    return held | ({shut.before} if shut and shut.database in held else set())


# ── What the programs read ───────────────────────────────────────────────────────────────────────


def database_url(folder: Path, name: str) -> str:
    return f"postgresql://code:{read(folder, 'postgres_password')}@postgres:5432/{name}"


def redis_url(folder: Path) -> str:
    return f"redis://:{read(folder, 'redis_password')}@redis:6379/0"


def write_redis(folder: Path) -> None:
    """Redis reads a file of its own. A broker holds nothing that must survive a restart."""
    password = read(folder, "redis_password")
    write(folder, "redis.conf", f'save ""\nappendonly no\nrequirepass {password}\n')


# ── A restored site ──────────────────────────────────────────────────────────────────────────────


def _closed(folder: Path) -> Closed | None:
    kept = folder / "closed"
    return Closed(**json.loads(kept.read_text(encoding="utf-8"))) if kept.exists() else None


def closed(folder: Path, release: int) -> Closed | None:
    # In this order: `closed` is written before the name it closes, so that is there by then.
    database = live(folder, release)
    kept = _closed(folder)
    return kept if kept is not None and kept.database == database else None


def switch(folder: Path, release: int, to: str, *, copied_at: str, recovery_key: str) -> None:
    """`to` is live, and closed. Restored again before it opened, the site still goes back to the
    last open one."""
    with locked(folder):
        now = closed(folder, release)
        before = live(folder, release) if now is None else now.before
        made = Closed(to, before, copied_at, recovery_key)
        write(folder, "closed", json.dumps(asdict(made)))
        _name(folder, {release: to})


def undo(folder: Path, release: int) -> Closed | None:
    """Back to the last open database; returns what was closed."""
    with locked(folder):
        was = closed(folder, release)
        if was is not None:
            _name(folder, {release: was.before})
            (folder / "closed").unlink()  # its database goes, and must never be meant again
        return was


def reopen(folder: Path, release: int) -> Closed | None:
    """The restored site opens, with a new secret key: no link or session made before works."""
    with locked(folder):
        was = closed(folder, release)
        if was is not None:
            write(folder, "code_secret_key", secrets.token_urlsafe(50))
            write(folder, "code_recovery_key", was.recovery_key)
            (folder / "closed").unlink()
        return was
