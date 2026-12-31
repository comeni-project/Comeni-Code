"""Backups (self-hosting part 8, B1 to B6) with stand-ins for restic and Postgres' tools, which are
in the image only: `ops/site/check.sh` runs the real ones."""

import json
import os
from datetime import timedelta
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.core.management import CommandError, call_command
from django.db import connections
from django.utils import timezone

from code_api.backups import _copies, _restic
from code_api.backups._notices import notices
from code_api.backups._restic import Failed
from code_api.backups.models import Backups

pytestmark = pytest.mark.django_db

KEY = "the-recovery-key-0042"
RESTIC = """#!/usr/bin/env python3
import json, os, sys
place, asked = os.environ["PLACE"], sys.argv[1:]
with open(f"{place}/calls", "a") as calls:
    calls.write(json.dumps(asked) + "\\n")
fails = json.load(open(f"{place}/fails"))
if asked[0] in fails:
    code, said = fails[asked[0]]
    print(said, file=sys.stderr)
    sys.exit(code)
if asked[0] == "snapshots":
    if not os.path.exists(f"{place}/copies"):
        sys.exit(10)
    if os.environ["RESTIC_PASSWORD"] != "the-recovery-key-0042":
        sys.exit(12)
    print(open(f"{place}/copies").read())
elif asked[0] == "init":
    open(f"{place}/copies", "w").write("[]")
elif asked[0] == "backup":
    from datetime import UTC, datetime
    tags = [asked[n + 1] for n, word in enumerate(asked) if word == "--tag"]
    held = json.load(open(f"{place}/copies"))
    held.append({"id": f"c{len(held)}", "time": datetime.now(UTC).isoformat(), "tags": tags})
    json.dump(held, open(f"{place}/copies", "w"))
elif asked[0] == "dump":
    sys.stdout.write("whole")
"""
PG_RESTORE = """#!/bin/sh
[ "$(cat)" = whole ] || { echo "could not read from input file: end of file" >&2; exit 1; }
"""


class Place:
    """Where copies are kept, and what restic was asked."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.fails()

    def fails(self, **why: tuple[int, str]) -> None:
        (self.folder / "fails").write_text(json.dumps(why))

    @property
    def calls(self) -> list[list[str]]:
        file = self.folder / "calls"
        lines = file.read_text().splitlines() if file.exists() else []
        return [json.loads(line) for line in lines]

    @property
    def asked(self) -> list[str]:
        return [call[0] for call in self.calls]


@pytest.fixture
def place(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, settings: Any) -> Place:
    for name, text in (("restic", RESTIC), ("pg_restore", PG_RESTORE)):
        (tmp_path / "bin").mkdir(exist_ok=True)
        (tmp_path / "bin" / name).write_text(text)
        (tmp_path / "bin" / name).chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:{os.environ['PATH']}")
    monkeypatch.setenv("PLACE", str(tmp_path))
    settings.CODE_BACKUPS, settings.CODE_RECOVERY_KEY = "folder", KEY
    settings.CODE_RELEASE = 8
    return Place(tmp_path)


@pytest.fixture
def running(place: Place) -> Place:
    _restic.make_repository()
    Backups.objects.create(pk=1, set_up=True)
    return place


def said() -> list[str]:
    return [notice.says for notice in notices()]


def aged(**ago: timedelta) -> None:
    Backups.objects.update(**{name: timezone.now() - by for name, by in ago.items()})


# ── Setting up ───────────────────────────────────────────────────────────────────────────────────


def foreign(**ago: float) -> dict[str, Any]:
    at = timezone.now() - timedelta(**ago)
    return {"id": "y", "time": at.isoformat(), "tags": ["site=other"]}


def backup(answer: str, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setattr("builtins.input", lambda _: answer)
    out = StringIO()
    call_command("backup", stdout=out)
    return out.getvalue()


def test_it_is_set_up_once_the_key_is_kept(place: Place, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(CommandError, match="Nothing was set up"):
        backup("0000", monkeypatch)
    assert "init" not in place.asked and not Backups.row().set_up
    out = backup("0042", monkeypatch)
    assert KEY in out and "Done." in out
    row = Backups.row()
    assert row.set_up and row.copied_at and row.read_at and said() == []
    assert KEY not in backup("", monkeypatch)  # again: only another copy, and nothing is asked
    assert place.asked.count("init") == 1 and place.asked.count("backup") == 2


def test_another_sites_copies_are_not_taken_over(
    place: Place, monkeypatch: pytest.MonkeyPatch
) -> None:
    place.fails(snapshots=(12, "Fatal: wrong password"))
    with pytest.raises(CommandError, match="does not open the copies there"):
        backup("0042", monkeypatch)
    assert "init" not in place.asked and not Backups.row().set_up


def test_it_says_what_is_missing(
    place: Place, monkeypatch: pytest.MonkeyPatch, settings: Any
) -> None:
    place.fails(snapshots=(10, ""), init=(1, "Fatal: mkdir /x: permission denied"))
    with pytest.raises(CommandError, match="chown -R 10001 backups"):
        backup("0042", monkeypatch)
    settings.CODE_BACKUPS = None
    with pytest.raises(CommandError, match="CODE_BACKUPS=folder"):
        backup("0042", monkeypatch)


# ── Each hour ────────────────────────────────────────────────────────────────────────────────────


def test_nothing_is_done_before_it_is_set_up(place: Place) -> None:
    _copies.hourly()
    assert place.calls == []


def test_an_hour_a_copy_and_a_day_a_reading(running: Place) -> None:
    _copies.hourly()
    assert running.asked.count("backup") == running.asked.count("dump") == 1
    copy = next(call for call in running.calls if call[0] == "backup")
    row = Backups.row()
    assert {f"site={row.site}", "release=8"} <= set(copy)
    assert "--exclude-table-data=django_session" in copy and "comeni-code" in copy
    _copies.hourly()  # the worker started again
    assert running.asked.count("backup") == 1
    aged(copied_at=timedelta(minutes=55))
    _copies.hourly()
    assert running.asked.count("backup") == 2 and running.asked.count("dump") == 1
    aged(copied_at=timedelta(hours=1), read_at=timedelta(hours=24))
    _copies.hourly()
    assert running.asked.count("dump") == 2
    forgot = next(call for call in running.calls if call[0] == "forget")
    assert forgot[forgot.index("--group-by") + 1] == ""
    assert forgot[forgot.index("--max-unused") + 1] == "0"


def test_only_one_runs_at_a_time(running: Place) -> None:
    other = connections.create_connection("default")
    try:
        with other.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(%s)", [_copies._LOCK])
        _copies.hourly()
        assert "backup" not in running.asked
    finally:
        other.close()
    _copies.hourly()
    assert "backup" in running.asked


def test_a_disk_that_is_gone_is_said_and_nothing_is_made_there(running: Place) -> None:
    _copies.hourly()
    running.fails(backup=(10, "Fatal: repository does not exist"))
    aged(copied_at=timedelta(hours=4))
    _copies.hourly()
    assert running.asked.count("init") == 1  # the fixture's
    (told,) = said()
    assert told.startswith("No backup was made since") and "may not be mounted" in told


def test_a_damaged_copy_is_said_and_no_old_one_is_deleted(running: Place) -> None:
    (running.folder / "bin/pg_restore").write_text("#!/bin/sh\necho 'end of file' >&2; exit 1\n")
    _copies.hourly()
    assert said() == ["The newest backup could not be read back: end of file."]
    assert "forget" not in running.asked


def test_why_restic_stopped_is_said_and_not_what_followed(running: Place) -> None:
    running.fails(dump=(1, "Fatal: the bucket is gone"))
    with pytest.raises(Failed, match="the bucket is gone"):
        _restic.pour("c0", ["-f", "/dev/null"])


def test_a_place_that_keeps_everything_still_has_good_copies(running: Place) -> None:
    running.fails(forget=(1, "Fatal: AccessDenied"))
    _copies.hourly()
    assert Backups.row().read_failed == ""
    assert said() == ["Old backups could not be deleted: AccessDenied."]


def test_another_site_in_the_same_place(running: Place) -> None:
    before = {"id": "x", "time": "2026-01-01T00:00:00Z", "tags": ["site=old"]}
    (running.folder / "copies").write_text(json.dumps([before]))
    _copies.hourly()  # what this site was restored from is no other site
    assert said() == [] and "forget" in running.asked
    aged(since=timedelta(days=90), copied_at=timedelta(hours=1), read_at=timedelta(hours=24))
    (running.folder / "copies").write_text(json.dumps([foreign(minutes=30)]))
    _copies.hourly()
    assert running.asked.count("forget") == 1 and "Another site writes" in said()[0]
    # A rehearsal that made one copy, long ago: it writes no more, and what it left goes in time.
    aged(copied_at=timedelta(hours=1), read_at=timedelta(hours=24))
    (running.folder / "copies").write_text(json.dumps([foreign(days=60)]))
    _copies.hourly()
    assert running.asked.count("forget") == 2 and said() == []


def test_the_lock_of_a_run_that_was_killed_is_taken_away_first(running: Place) -> None:
    _copies.hourly()
    assert running.asked.index("unlock") < running.asked.index("backup")


def test_a_place_that_refuses_to_delete_is_read_all_the_same(running: Place) -> None:
    running.fails(unlock=(1, "Fatal: 403 Forbidden"), forget=(11, "Fatal: locked"))
    _copies.hourly()
    row = Backups.row()
    assert row.copied_at and row.read_at and (row.copy_failed, row.read_failed) == ("", "")
    assert said() == ["Old backups could not be deleted: 403 Forbidden."]
    assert all("--no-lock" in call for call in running.calls if call[0] in ("check", "dump"))


def test_a_new_disk_is_begun_only_when_a_person_says_so(
    running: Place, monkeypatch: pytest.MonkeyPatch
) -> None:
    (running.folder / "copies").unlink()
    with pytest.raises(CommandError, match="may not be mounted"):
        backup("", monkeypatch)
    assert running.asked.count("init") == 1  # the fixture's
    assert "Done." in backup("new", monkeypatch)
    assert running.asked.count("init") == 2


def test_the_command_waits_for_a_run_that_is_going(
    running: Place, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = connections.create_connection("default")
    other.ensure_connection()
    with other.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_lock(%s)", [_copies._LOCK])
    waited: list[float] = []

    def sleep(seconds: float) -> None:
        waited.append(seconds)
        other.close()  # it ends

    monkeypatch.setattr("time.sleep", sleep)
    assert "Done." in backup("", monkeypatch)
    assert waited and running.asked.count("backup") == 1


def test_a_clock_that_was_far_ahead_stops_nothing(running: Place) -> None:
    aged(copied_at=-timedelta(days=400), read_at=-timedelta(days=400))
    assert len(said()) == 2
    _copies.hourly()
    assert running.asked.count("backup") == running.asked.count("dump") == 1 and said() == []


@pytest.mark.parametrize(
    ("printed", "why"),
    [
        (
            "Fatal: unable to open: 401\nIs there a repository?\nrest:http://h/\n",
            "unable to open: 401",
        ),
        ('{"message_type":"exit_error","code":1,"message":"Fatal: no bucket"}', "no bucket"),
        (
            "subprocess pg_dump: pg_dump: error: no server\nFatal: not saved",
            "pg_dump: error: no server",
        ),
        ('Fatal: parse "https://user:S3%C@h/": invalid', 'parse "https://…@h/": invalid'),
    ],
)
def test_the_reason_is_what_is_said_and_never_a_password(
    settings: Any, printed: str, why: str
) -> None:
    settings.CODE_BACKUPS = "rest:https://h/"
    assert why in str(Failed(1, printed)) and "S3" not in str(Failed(1, printed))
    assert "Is there" not in str(Failed(1, printed))


def test_what_an_operator_is_told(place: Place, settings: Any) -> None:
    assert said() == ["This site has no backups. Set them up on the server: ./site backup"]
    aged(since=timedelta(days=9))
    Backups.objects.update(set_up=True)
    late, unread = said()
    assert "Is the worker running?" in late and "could not be read back" in unread
    settings.CODE_BACKUPS = "none"
    assert said() == []
    settings.CODE_BACKUPS, settings.CODE_RELEASE = None, 0
    assert said() == []
