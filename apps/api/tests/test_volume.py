"""Which database is live, and whether the site is closed (self-hosting part 8, B7 to B9)."""

from pathlib import Path

import pytest

from code_api.config import volume
from code_api.config.prepare import make


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    make(tmp_path)
    volume.derive(tmp_path)
    return tmp_path


def stands(folder: Path) -> tuple[str, str, str]:
    """What the programs would read: the database, and whether the site is closed."""
    url = volume.read(folder, "code_database_url").rsplit("/", 1)[1]
    return volume.read(folder, "database"), url, volume.read(folder, "code_closed")


def restored(folder: Path, to: str) -> None:
    volume.switch(folder, to, copied_at="2026-12-31T10:00:00Z", recovery_key=f"key of {to}")


def test_a_restored_site_is_live_and_closed(folder: Path) -> None:
    assert stands(folder) == ("code", "code", "false")
    restored(folder, "code_2")
    assert stands(folder) == ("code_2", "code_2", "true")


@pytest.mark.parametrize("writes", range(6))
def test_wherever_it_stops_one_whole_site_is_left(
    folder: Path, monkeypatch: pytest.MonkeyPatch, writes: int
) -> None:
    before = {path.name: path.read_text() for path in folder.iterdir()}
    replace, done = Path.replace, 0

    def dies(source: Path, target: Path) -> Path:
        nonlocal done
        if done == writes:
            raise KeyboardInterrupt
        done += 1
        return replace(source, target)

    with monkeypatch.context() as patched, pytest.raises(KeyboardInterrupt):
        patched.setattr(Path, "replace", dies)
        restored(folder, "code_2")
    database, url, shut = stands(folder)
    assert (url, shut) != ("code_2", "false")  # never the new one, open
    make(folder)  # the next start
    volume.derive(folder)
    after = ("code", "code", "false") if writes < 2 else ("code_2", "code_2", "true")
    assert stands(folder) == after
    if writes < 2:
        kept = {name: text for name, text in before.items() if name != "closed"}
        assert all(volume.read(folder, name) == text for name, text in kept.items())


def test_it_can_be_undone_even_restored_twice(folder: Path) -> None:
    key = volume.read(folder, "code_secret_key")
    restored(folder, "code_2")
    restored(folder, "code_3")
    was = volume.undo(folder)
    assert was is not None and (was.database, was.before) == ("code_3", "code")
    assert stands(folder) == ("code", "code", "false")
    assert volume.read(folder, "code_secret_key") == key  # and nobody was signed out
    assert volume.undo(folder) is None


def test_opening_ends_every_link_and_keeps_the_key_it_was_given(folder: Path) -> None:
    key = volume.read(folder, "code_secret_key")
    restored(folder, "code_2")
    assert volume.reopen(folder) is not None
    assert stands(folder) == ("code_2", "code_2", "false")
    assert volume.read(folder, "code_secret_key") != key
    assert volume.read(folder, "code_recovery_key") == "key of code_2"
    assert volume.reopen(folder) is None and volume.closed(folder) is None
