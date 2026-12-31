"""A restore, and opening what it left (self-hosting part 8, B7, B9). The whole way, with a real
restic and two servers, is in `ops/site/check.sh`."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.contrib.sessions.models import Session
from django.core.management import CommandError, call_command
from django.utils import timezone

from code_api.accounts import restored
from code_api.accounts.models import AccessEvent, User
from code_api.accounts.services import Role
from code_api.backups import _restic, _restore
from code_api.backups._restic import Copy, Failed
from code_api.backups._restore import CannotRestore
from code_api.backups.models import Backups
from code_api.config import volume
from code_api.config.prepare import make

pytestmark = pytest.mark.django_db

GIB = 1024**3


@pytest.fixture
def folder(tmp_path: Path, settings: Any, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("CODE_RELEASE", "8")
    make(tmp_path)
    settings.CODE_SECRETS_DIR, settings.CODE_BACKUPS = tmp_path, "folder"
    settings.CODE_RECOVERY_KEY = volume.read(tmp_path, "code_recovery_key")
    settings.CODE_RELEASE = 8
    settings.CODE_WEB_ORIGIN = "https://code.example.org"
    return tmp_path


def copy(release: int = 8, size: int = 0) -> Copy:
    tags = {"release": str(release), "size": str(size)}
    return Copy("c0", datetime(2026, 12, 31, 10, tzinfo=UTC), tags)


class Typed:
    """What a person answers, in order."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, *answers: str) -> None:
        left: Iterator[str] = iter(answers)
        monkeypatch.setattr("builtins.input", lambda _="": next(left))


@pytest.fixture
def filled(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Stand-ins for what needs restic and databases; what was dropped and filled, in order."""
    done: list[str] = []
    monkeypatch.setattr(_restic, "copies", lambda key=None: [copy()])
    monkeypatch.setattr(_restore, "drop_leftovers", lambda: done.append("leftovers"))
    monkeypatch.setattr(_restore, "drop", lambda name: done.append(f"drop {name}"))

    def fill(copy: Copy, key: str, data: Path) -> str:
        done.append("fill")
        return "code_2"

    monkeypatch.setattr(_restore, "fill", fill)
    stands = _restore.stands
    monkeypatch.setattr(_restore, "stands", lambda name=None: "3 people" if name else stands())
    return done


def restore(tmp: Path, *options: str) -> str:
    out = StringIO()
    call_command("restore", *options, "--data", str(tmp), stdout=out)
    return out.getvalue()


def test_a_restore_ends_live_and_closed_and_can_be_undone(
    folder: Path, filled: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    Typed(monkeypatch, "", "restore")
    said = restore(folder)
    assert "Live now at https://code.example.org: 0 people, no answers." in said
    assert "It is in place, and closed" in said
    closed = volume.closed(folder, 8)
    assert closed is not None and (closed.database, closed.before) == ("code_2", "code")
    restore(folder, "--undo")
    assert volume.closed(folder, 8) is None and filled[-1] == "leftovers"
    assert "no restored site" in restore(folder, "--undo")  # and `./site` starts it again


def test_a_copy_of_weeks_ago_can_be_chosen(
    folder: Path, filled: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    newest = datetime(2026, 12, 31, 10, tzinfo=UTC)
    kept = [Copy(f"h{n}", newest - timedelta(hours=n), {"site": "aaaa1"}) for n in range(48)]
    kept += [Copy(f"d{n}", newest - timedelta(days=n), {"site": "aaaa1"}) for n in range(2, 30)]
    monkeypatch.setattr(_restic, "copies", lambda key=None: kept)
    Typed(monkeypatch, "36", "restore")
    said = restore(folder)
    assert "2 December 2026, 10:00" in said and "  site " not in said
    closed = volume.closed(folder, 8)
    assert closed is not None and closed.copied_at.startswith("2026-12-02")


def test_with_two_sites_copies_the_newest_is_not_assumed(
    folder: Path, filled: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    at = datetime(2026, 12, 31, 10, tzinfo=UTC)
    kept = [Copy("a", at, {"site": "aaaa1"}), Copy("b", at, {"site": "bbbb1"})]
    monkeypatch.setattr(_restic, "copies", lambda key=None: kept)
    Typed(monkeypatch, "")
    with pytest.raises(CommandError, match="not a number"):
        restore(folder)


@pytest.mark.parametrize("answers", [("", "yes"), ("9",), ("x",)])
def test_nothing_is_written_until_it_is_asked_for(
    folder: Path, filled: list[str], monkeypatch: pytest.MonkeyPatch, answers: tuple[str, ...]
) -> None:
    Typed(monkeypatch, *answers)
    with pytest.raises(CommandError, match="Nothing has changed"):
        restore(folder)
    assert filled == [] and volume.closed(folder, 8) is None


def test_a_new_server_is_given_the_key(
    folder: Path, filled: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def copies(key: str) -> list[Copy]:
        if key != "the old key":
            raise Failed(_restic.WRONG_KEY, "")
        return [copy()]

    monkeypatch.setattr(_restic, "copies", copies)
    monkeypatch.setattr("sys.stdin", StringIO())  # no terminal
    Typed(monkeypatch, "the old key", "", "restore")
    restore(folder)
    closed = volume.closed(folder, 8)
    assert closed is not None and closed.recovery_key == "the old key"


def test_what_is_refused_before_anything_is_written(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(CannotRestore, match="install release 9 or newer first"):
        _restore.refuse_early(copy(release=9), folder)
    with pytest.raises(CannotRestore, match="GB free, and this needs"):
        _restore.refuse_early(copy(size=10**7 * GIB), folder)
    _restore.refuse_early(copy(release=7), folder)


@pytest.mark.django_db(transaction=True)
def test_a_copy_that_cannot_be_used_leaves_no_database(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_restore, "beside", lambda name: "default")
    before = _restore._databases()

    def cut_short(*_: Any, **__: Any) -> None:
        assert len(_restore._databases()) == len(before) + 1
        raise Failed(1, "end of file")

    monkeypatch.setattr(_restic, "pour", cut_short)
    with pytest.raises(Failed):
        _restore.fill(copy(), None, folder)
    assert _restore._databases() == before


# ── Opening ──────────────────────────────────────────────────────────────────────────────────────


def person(email: str, role: str = "", **more: Any) -> User:
    return User.objects.create_user(email, password="a password of theirs", role=role, **more)


@pytest.fixture
def closed(folder: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    volume.switch(folder, 8, "code_2", copied_at="2026-12-31T10:00:00+00:00", recovery_key="given")
    monkeypatch.setattr(_restore, "drop_leftovers", lambda: None)
    monkeypatch.setattr("code_api.accounts.services.since", lambda before: None)
    return folder


def open_site() -> str:
    out = StringIO()
    call_command("open_site", stdout=out)
    return out.getvalue()


def test_whoever_left_can_be_removed_though_they_are_the_only_operator(
    closed: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bob = person("bob@example.org", Role.OPERATOR)

    def ada(name: str) -> None:
        assert name == "createsuperuser"
        User.objects.create_superuser("ada@example.org", "a password of theirs")

    monkeypatch.setattr("code_api.backups.management.commands.open_site.call_command", ada)
    Typed(monkeypatch, "bob@example.org", "new", "BOB@example.org", "", "code.example.org")
    said = open_site()
    assert "Type `new` to add one" in said  # the first time, nobody else could run the site
    bob.refresh_from_db()
    assert not bob.is_active and volume.closed(closed, 8) is None
    event = AccessEvent.objects.filter(account=bob).latest("pk")
    assert (event.kind, event.by) == ("deactivated", None)


def test_it_does_not_open_without_an_operator_or_its_address(
    closed: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    Typed(monkeypatch, "", "", "")
    with pytest.raises(StopIteration):
        open_site()  # it goes on asking
    person("ada@example.org", Role.OPERATOR)
    Typed(monkeypatch, "", "another.example.org")
    with pytest.raises(CommandError, match="stays closed"):
        open_site()
    assert volume.closed(closed, 8) is not None


def test_an_opened_site_begins_its_own_backups_and_ends_every_session(
    closed: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    person("ada@example.org", Role.OPERATOR)
    old = Backups.objects.create(pk=1, set_up=True, copied_at=timezone.now(), copy_failed="x")
    Session.objects.create(session_key="k", session_data="", expire_date=timezone.now())
    Typed(monkeypatch, "", "https://code.example.org/")
    open_site()
    row = Backups.row()
    assert (row.set_up, row.copied_at, row.copy_failed) == (True, None, "") and row.site != old.site
    assert not Session.objects.exists()
    assert volume.read(closed, "code_recovery_key") == "given"
    assert "This site is open" in open_site()  # and `./site` starts it again


def test_what_was_done_since_the_copy(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only one database here: the other's rows are given."""
    names = ("gone", "same", "stopped", "raised")
    gone, same, stopped, raised = (person(f"{name}@example.org") for name in names)
    before = [
        (gone.public_id, "", False, timezone.now()),
        (same.public_id, "", True, None),
        (stopped.public_id, "", False, None),
        (raised.public_id, "reviewer", True, None),
    ]

    class Other:
        def values_list(self, *_: str) -> list[Any]:
            return before

    monkeypatch.setattr(User.objects, "using", lambda _: Other(), raising=False)
    since = restored.since("code")
    assert since is not None and since.deleted == [gone]
    assert since.changed == [
        "raised@example.org was made reviewer",
        "stopped@example.org was deactivated",
    ]
    restored.delete_again(since.deleted)
    gone.refresh_from_db()
    assert gone.deleted_at is not None and "gone@" not in gone.email
    before.clear()
    assert restored.since("code") is None  # a new server held nobody
