"""Which database is whose, and whether the site is closed (self-hosting parts 8 and 9)."""

from collections.abc import Callable
from pathlib import Path

import pytest

from code_api.config import volume
from code_api.config.prepare import make


@pytest.fixture
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("CODE_RELEASE", "8")
    make(tmp_path)
    return tmp_path


def stands(folder: Path, release: int = 8) -> tuple[str, bool]:
    """What a program would read: its database, and whether the site is closed."""
    shut = volume.upgrading(folder, release) or volume.closed(folder, release) is not None
    return volume.live(folder, release), shut


def restored(folder: Path, to: str) -> None:
    volume.switch(folder, 8, to, copied_at="2026-12-31T10:00:00Z", recovery_key=f"key of {to}")


def cut(monkeypatch: pytest.MonkeyPatch, writes: int, act: Callable[[], object]) -> bool:
    """Do it, and die when that many files were written; whether it died."""
    replace, done = Path.replace, 0

    def dies(source: Path, target: Path) -> Path:
        nonlocal done
        if done == writes:
            raise KeyboardInterrupt
        done += 1
        return replace(source, target)

    with monkeypatch.context() as patched:
        patched.setattr(Path, "replace", dies)
        try:
            act()
        except KeyboardInterrupt:
            return True
    return False


def test_a_restored_site_is_live_and_closed(folder: Path) -> None:
    assert stands(folder) == ("code", False)
    restored(folder, "code_2")
    assert stands(folder) == ("code_2", True) and volume.named(folder) == {"code", "code_2"}


@pytest.mark.parametrize("writes", range(3))
def test_wherever_a_restore_stops_one_whole_site_is_left(
    folder: Path, monkeypatch: pytest.MonkeyPatch, writes: int
) -> None:
    died = cut(monkeypatch, writes, lambda: restored(folder, "code_2"))
    assert died == (writes < 2)
    assert stands(folder) == (("code", False) if died else ("code_2", True))


@pytest.mark.parametrize("writes", range(3))
def test_wherever_opening_stops_it_is_closed_or_whole(
    folder: Path, monkeypatch: pytest.MonkeyPatch, writes: int
) -> None:
    restored(folder, "code_2")
    died = cut(monkeypatch, writes, lambda: volume.reopen(folder, 8))
    assert died == (writes < 2) and stands(folder) == ("code_2", died)


@pytest.mark.parametrize("writes", range(2))
def test_an_upgrade_is_one_write_each_time(
    folder: Path, monkeypatch: pytest.MonkeyPatch, writes: int
) -> None:
    died = cut(monkeypatch, writes, lambda: volume.arm(folder, 9, "code_2"))
    assert died == (writes < 1) and stands(folder) == ("code", False)
    volume.arm(folder, 9, "code_2")
    assert stands(folder, 9) == ("code_2", True)
    died = cut(monkeypatch, writes, lambda: volume.confirm(folder, 9))
    assert stands(folder, 9) == ("code_2", died)
    assert volume.named(folder) == ({"code", "code_2"} if died else {"code_2"})


def test_it_can_be_undone_even_restored_twice(folder: Path) -> None:
    key = volume.read(folder, "code_secret_key")
    restored(folder, "code_2")
    restored(folder, "code_3")
    assert volume.named(folder) == {"code", "code_3"}
    was = volume.undo(folder, 8)
    assert was is not None and (was.database, was.before) == ("code_3", "code")
    assert stands(folder) == ("code", False) and volume.named(folder) == {"code"}
    assert volume.read(folder, "code_secret_key") == key  # and nobody was signed out
    assert volume.undo(folder, 8) is None


def test_a_restore_that_was_undone_does_not_close_the_next_release(folder: Path) -> None:
    restored(folder, "code_2")
    volume.undo(folder, 8)
    volume.arm(folder, 9, "code_2")
    volume.confirm(folder, 9)
    assert stands(folder, 9) == ("code_2", False) and volume.named(folder) == {"code_2"}


def test_opening_ends_every_link_and_keeps_the_key_it_was_given(folder: Path) -> None:
    key = volume.read(folder, "code_secret_key")
    restored(folder, "code_2")
    assert volume.reopen(folder, 8) is not None
    assert stands(folder) == ("code_2", False)
    assert volume.read(folder, "code_secret_key") != key
    assert volume.read(folder, "code_recovery_key") == "key of code_2"
    assert volume.reopen(folder, 8) is None and volume.closed(folder, 8) is None
