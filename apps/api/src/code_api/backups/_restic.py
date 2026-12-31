"""The one place that starts restic (self-hosting part 8, B1), with Postgres' own tools beside it.
Every call has a time limit: restic asks an address that does not answer again for minutes."""

import json
import os
import re
import signal
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from django.conf import settings

from code_api.config.env import for_a_program

FOLDER = "/var/lib/code/backups"  # `./backups` beside the Compose file
HOST = "comeni-code"  # not the container's name, which changes: copies are found and deleted by it
FILE = "database.dump"
SHORT, LONG = 5 * 60, 50 * 60
WORKER = 10001  # the user the worker is, and so whose the copies are
NO_REPOSITORY, LOCKED, WRONG_KEY = 10, 11, 12


class Failed(Exception):
    """What restic refused, in a sentence for whoever runs the site."""

    def __init__(self, code: int, said: str) -> None:
        self.code = code
        why = _why(said) or f"restic ended with {code}"
        if "permission denied" in said and settings.CODE_BACKUPS == "folder":
            why = "the folder `backups` cannot be written to: sudo chown -R 10001 backups"
        super().__init__(
            {
                NO_REPOSITORY: "there are no copies there. A disk or share may not be mounted",
                LOCKED: "a run that was stopped still holds it, for up to half an hour",
                WRONG_KEY: "the recovery key does not open the copies there",
            }.get(code, why)
        )


def _why(said: str) -> str:
    """The line that gives the reason: restic writes more after it, and as JSON when asked for that.
    An address may hold a password, which restic hides only where it can read the address."""
    lines = [line.strip() for line in said.splitlines() if line.strip()]
    for number, line in enumerate(lines):
        if line.startswith("{"):
            lines[number] = str(json.loads(line).get("message", line))
    reasons = [line for line in lines if re.search(r"^Fatal: |pg_\w+: error: ", line)]
    chosen = (reasons or lines[-1:] or [""])[0].removeprefix("Fatal: ")
    return re.sub(r"//\S*@", "//…@", chosen)[:300]


@dataclass(frozen=True)
class Copy:
    id: str
    at: datetime
    tags: dict[str, str]

    @property
    def site(self) -> str:
        """Enough of its mark to tell two apart."""
        return self.tags.get("site", "")[:4]

    @property
    def release(self) -> int:
        return int(self.tags.get("release", 0))

    @property
    def size(self) -> int:
        """The database's, in bytes."""
        return int(self.tags.get("size", 0))


def where() -> str | None:
    """The repository, in restic's words; None where nothing is copied."""
    given: str | None = settings.CODE_BACKUPS
    return FOLDER if given == "folder" else None if given == "none" else given


def _env(key: str | None = None) -> dict[str, str]:
    held = settings.DATABASES["default"]
    return for_a_program(
        RESTIC_REPOSITORY=where() or "",
        RESTIC_PASSWORD=key or settings.CODE_RECOVERY_KEY or "",
        RESTIC_CACHE_DIR="/tmp/restic",  # noqa: S108 - the container's own
        PGHOST=held["HOST"],
        PGPORT=held["PORT"] or "5432",
        PGUSER=held["USER"],
        PGPASSWORD=held["PASSWORD"],
    )


def _user() -> int | None:
    """A restore runs as root, whom a network share may refuse what the worker wrote there."""
    return WORKER if os.geteuid() == 0 else None


def run(*asked: str, key: str | None = None, limit: int = SHORT) -> str:
    pipe = subprocess.PIPE
    with subprocess.Popen(
        ["restic", *asked], env=_env(key), stdout=pipe, stderr=pipe, text=True, user=_user()
    ) as restic:
        try:
            out, said = restic.communicate(timeout=limit)
        except subprocess.TimeoutExpired:
            _stop(restic)
            raise Failed(-1, f"it did not answer in {limit // 60} minutes") from None
    if restic.returncode:
        raise Failed(restic.returncode, said)
    return out


def _stop(program: subprocess.Popen[Any]) -> None:
    """Asked first, so that restic takes its lock away."""
    program.terminate()
    try:
        program.communicate(timeout=20)
    except subprocess.TimeoutExpired:
        program.kill()


def make_repository() -> None:
    run("init")


def copies(key: str | None = None) -> list[Copy]:
    """Every copy there, the newest first. It takes no lock, so it can always look."""
    found: list[dict[str, Any]] = json.loads(run("snapshots", "--json", "--no-lock", key=key))
    read = [
        Copy(
            id=each["id"],
            at=datetime.fromisoformat(each["time"]),
            tags=dict(tag.split("=", 1) for tag in each.get("tags") or [] if "=" in tag),
        )
        for each in found
    ]
    return sorted(read, key=lambda copy: copy.at, reverse=True)


def copy(name: str, tags: dict[str, str]) -> None:
    """The database `name`, straight into restic: never through this disk, which it could fill.
    Uncompressed, so restic stores only what changed. Sessions stay out: each is a sign-in."""
    marked = [part for key, value in tags.items() for part in ("--tag", f"{key}={value}")]
    dump = ["pg_dump", "-Fc", "-Z0", "--exclude-table-data=django_session", name]
    from_dump = ["--stdin-filename", FILE, "--stdin-from-command", "--", *dump]
    run("backup", "--quiet", "--host", HOST, *marked, *from_dump, limit=LONG)


def pour(
    copy_id: str, into: Sequence[str], *, key: str | None = None, limit: int | None = LONG
) -> None:
    """A copy, whole, through `pg_restore` with `into`: every byte is read from where it is kept."""
    dump = ["restic", "dump", "--no-lock", copy_id, FILE]
    env = _env(key)
    with (
        subprocess.Popen(
            dump, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, user=_user()
        ) as source,
        subprocess.Popen(
            ["pg_restore", *into], env=env, stdin=source.stdout, stderr=subprocess.PIPE
        ) as target,
    ):
        assert source.stdout is not None and source.stderr is not None
        source.stdout.close()  # so that restic hears when pg_restore stops
        try:
            _, said = target.communicate(timeout=limit)
            why = source.stderr.read()
            source.wait(SHORT)
        except subprocess.TimeoutExpired:
            source.kill()
            target.kill()
            raise Failed(-1, "it took too long") from None
    # Both are asked. A dump cut short ends pg_restore too, and then restic alone says why; the
    # other way round, restic only finds nobody listening.
    unheard = source.returncode == -signal.SIGPIPE or b"roken pipe" in why
    if source.returncode and not (target.returncode and unheard):
        raise Failed(source.returncode, why.decode(errors="replace"))
    if target.returncode:
        raise Failed(target.returncode, said.decode(errors="replace"))


def check(part: int, of: int) -> None:
    """Read one part of everything that is kept: a damaged file shows only when it is read. Without
    a lock, which a place that lets nothing be deleted would keep."""
    run("check", "--quiet", "--no-lock", f"--read-data-subset={part}/{of}", limit=LONG)


def unlock() -> None:
    """Take away the lock of a run that was killed, once it is half an hour old."""
    run("unlock", "--quiet")


def forget() -> None:
    """Keep 48 hours hourly and 30 days daily, by date: by count, old ones stay for as long as there
    are few. And leave nothing of the rest readable, which by default some is."""
    run(
        *("forget", "--quiet", "--group-by", "", "--prune", "--max-unused", "0"),
        *("--keep-within-hourly", "48h", "--keep-within-daily", "30d"),
        limit=LONG,
    )
