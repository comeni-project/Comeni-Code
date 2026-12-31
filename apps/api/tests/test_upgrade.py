"""What an upgrade refuses before it stops the site, and what it leaves (self-hosting part 9). The
whole way, with real releases, databases and kills, is in `ops/site/upgrade.sh`."""

from io import StringIO
from pathlib import Path
from typing import Any

import pytest
from django.core.management import CommandError, call_command

from code_api.backups import _restore, _upgrade
from code_api.config import volume
from code_api.config.prepare import make
from code_api.health import probe

GIB = 1024**3


@pytest.fixture
def folder(tmp_path: Path, settings: Any, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Release 8's site, looked at by release 9."""
    monkeypatch.setenv("CODE_RELEASE", "8")
    make(tmp_path)
    settings.CODE_SECRETS_DIR, settings.CODE_RELEASE = tmp_path, 9
    monkeypatch.setattr(_upgrade, "_size", lambda database: 0)
    return tmp_path


def step(name: str, folder: Path) -> str:
    out = StringIO()
    call_command("upgrade", name, "--data", str(folder), stdout=out)
    return out.getvalue()


def test_a_newer_release_may_take_over(folder: Path) -> None:
    assert "From release 8 to release 9." in step("check", folder)


@pytest.mark.parametrize(("release", "why"), [(8, "already runs release 8"), (7, "is newer than")])
def test_not_the_same_nor_an_older_one(folder: Path, settings: Any, release: int, why: str) -> None:
    settings.CODE_RELEASE = release
    with pytest.raises(CommandError, match=why):
        step("check", folder)


def test_not_a_restored_site_that_waits(folder: Path) -> None:
    volume.switch(folder, 8, "code_2", copied_at="", recovery_key="k")
    with pytest.raises(CommandError, match="waits to be opened"):
        step("check", folder)


def test_there_must_be_room_for_two(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[int] = []
    monkeypatch.setattr(_upgrade, "_size", lambda database: 3 * GIB)
    monkeypatch.setattr(_restore, "refuse_without_room", lambda size, data: asked.append(size))
    step("check", folder)
    assert asked == [6 * GIB]


@pytest.mark.parametrize("command", [("restore",), ("restore", "--undo"), ("open_site",)])
def test_nothing_else_is_done_while_one_is_unfinished(
    folder: Path, command: tuple[str, ...]
) -> None:
    volume.arm(folder, 9, "code_2")
    assert "unfinished" in step("state", folder)
    with pytest.raises(CommandError, match="An upgrade is not finished"):
        call_command(*command)
    volume.confirm(folder, 9)
    assert "settled" in step("state", folder)


def test_the_room_that_is_kept_goes_before_the_copy_does(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reserve = folder / volume.RESERVE
    monkeypatch.setattr(_restore, "_databases", set)
    monkeypatch.setattr(_restore, "KEPT", 4096)
    monkeypatch.setattr(_restore, "postgres", lambda sql: [])
    left: list[bool] = []
    monkeypatch.setattr(_restore, "drop", lambda name: left.append(reserve.exists()))
    with pytest.raises(OSError, match="full"), _restore.filled(folder, "{name}") as name:
        assert name == "code_2" and reserve.stat().st_size == 4096
        raise OSError("full")
    assert left == [False]


def test_a_release_is_well_only_when_nothing_is_down(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(probe, "status", lambda url: 503)
    assert (probe.main(), probe.main(whole=True)) == (0, 1)
    monkeypatch.setattr(probe, "status", lambda url: 200)
    assert probe.main(whole=True) == 0
