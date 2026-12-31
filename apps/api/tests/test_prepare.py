"""What a site's first container makes before anything else starts (self-hosting part 7, I4, I5)."""

import fcntl
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

from code_api.config import prepare, volume
from code_api.config.env import load

MADE = tuple(prepare.MADE)
SITE = {"CODE_WEB_ORIGIN": "https://code.example.org", "CODE_SIGN_UP": "closed"}


@pytest.fixture
def site(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A site's folders, and no `CODE_*` variable but the ones it is given."""
    for name in [name for name in os.environ if name.startswith("CODE_")]:
        monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)  # no `.env`
    (tmp_path / "secrets").mkdir()
    (tmp_path / "data").mkdir()
    (tmp_path / "tls").mkdir()
    for name, value in SITE.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("CODE_SECRETS_DIR", str(tmp_path / "secrets"))
    return tmp_path


def run(site: Path) -> int:
    return prepare.main(site / "secrets", site / "data", site / "tls")


def held(site: Path) -> dict[str, str]:
    return {path.name: path.read_text() for path in (site / "secrets").iterdir()}


def test_a_new_site_has_all_it_needs(site: Path) -> None:
    assert run(site) == 0
    found = held(site)
    assert set(found) == {*MADE, "redis.conf"} and load().closed is False
    assert len({found[name] for name in MADE}) == len(MADE) and len(found["code_secret_key"]) >= 50
    Fernet(found["code_settings_key"])
    env = load()
    assert env.secret_key.get_secret_value() == found["code_secret_key"]
    password = found["postgres_password"]
    assert env.database_url.get_secret_value() == f"postgresql://code:{password}@postgres:5432/code"
    assert env.redis_url.get_secret_value() == f"redis://:{found['redis_password']}@redis:6379/0"
    assert f"requirepass {found['redis_password']}\n" in found["redis.conf"]


def test_a_second_run_changes_nothing(site: Path) -> None:
    run(site)
    before = held(site)
    assert run(site) == 0 and held(site) == before


@pytest.mark.parametrize("stops_after", range(len(MADE)))
def test_one_that_was_killed_is_finished_and_changes_nothing(
    site: Path, monkeypatch: pytest.MonkeyPatch, stops_after: int
) -> None:
    replace, calls = Path.replace, 0

    def dies(source: Path, target: Path) -> Path:
        nonlocal calls
        if calls == stops_after:
            raise KeyboardInterrupt
        calls += 1
        return replace(source, target)

    with monkeypatch.context() as patched, pytest.raises(KeyboardInterrupt):
        patched.setattr(Path, "replace", dies)
        run(site)
    before = {name: text for name, text in held(site).items() if name in MADE}
    assert len(before) == stops_after
    assert [name for name in held(site) if name.startswith(".")]  # as a killed one leaves it
    assert run(site) == 0
    after = held(site)
    assert before.items() <= after.items() and set(MADE) <= set(after)
    assert not [name for name in after if name.startswith(".")]


def test_a_second_run_at_once_waits_for_the_first(site: Path) -> None:
    folders = [str(site / name) for name in ("secrets", "data", "tls")]
    first = os.open(site / "secrets", os.O_RDONLY)
    fcntl.flock(first, fcntl.LOCK_EX)
    second = subprocess.Popen([sys.executable, "-m", "code_api.config.prepare", *folders])
    with pytest.raises(subprocess.TimeoutExpired):
        second.wait(3)
    assert held(site) == {}
    os.close(first)
    assert second.wait(30) == 0 and set(MADE) <= set(held(site))


@pytest.mark.parametrize("lost", ["postgres_password", "code_settings_key"])
def test_a_database_without_its_secrets_stops(
    site: Path, capsys: pytest.CaptureFixture[str], lost: str
) -> None:
    run(site)
    (site / "data" / "18").mkdir()
    assert run(site) == 0
    (site / "secrets" / lost).unlink()
    assert run(site) == 1
    assert lost in capsys.readouterr().err and lost not in held(site)


def test_a_site_from_before_a_secret_was_added_starts(site: Path) -> None:
    run(site)
    (site / "data" / "18").mkdir()
    (site / "secrets" / "code_recovery_key").unlink()
    assert run(site) == 0 and held(site)["code_recovery_key"]


def test_a_new_database_volume_begins_with_the_first_database(site: Path) -> None:
    run(site)
    volume.switch(site / "secrets", 0, "code_2", copied_at="", recovery_key="k")
    assert load().closed
    assert run(site) == 0
    assert volume.databases(site / "secrets") == {0: "code"} and not load().closed


def test_who_reads_them_can(site: Path) -> None:
    """Postgres and Redis run as other users; the volume is only in our containers."""
    run(site)
    for path in (site / "secrets").iterdir():
        assert stat.S_IMODE(path.stat().st_mode) == 0o444, path.name


@pytest.mark.parametrize(
    ("name", "value", "said"),
    [
        ("CODE_WEB_ORIGIN", "code.example.org", "CODE_WEB_ORIGIN: must be like https://"),
        ("CODE_SIGN_UP", "maybe", "CODE_SIGN_UP: "),
        ("CODE_SMTP_PORT", "many", "CODE_SMTP_PORT: "),
        ("CODE_SECRET_KEY", "short-and-secret", "CODE_SECRET_KEY: this site keeps its own"),
        ("CODE_DATABASE_URL", "postgresql://a:b@c/d", "CODE_DATABASE_URL: this site keeps"),
        ("CODE_TLS", "yes", "CODE_TLS: must be auto"),
        ("CODE_TLS", "files", "CODE_TLS: files needs tls/privkey.pem"),
    ],
)
def test_a_wrong_setting_is_said_plainly(
    site: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    name: str,
    value: str,
    said: str,
) -> None:
    monkeypatch.setenv(name, value)
    assert run(site) == 1
    err = capsys.readouterr().err
    assert said in err and "Traceback" not in err and "short-and-secret" not in err


def test_https_needs_an_https_address(
    site: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("CODE_WEB_ORIGIN", "http://code.example.org")
    monkeypatch.setenv("CODE_TLS", "auto")
    assert run(site) == 1
    assert "must start with https://" in capsys.readouterr().err


# ── An upgrade (part 9, U1 to U3) ────────────────────────────────────────────────────────────────


@pytest.fixture
def two(site: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Release 8's site, and release 9 with a copy, waiting to be confirmed."""
    monkeypatch.setenv("CODE_RELEASE", "8")
    run(site)
    (site / "data" / "18").mkdir()
    volume.arm(site / "secrets", 9, "code_2")
    return site


def opens(monkeypatch: pytest.MonkeyPatch, release: int) -> tuple[str, bool]:
    """The database a program of that release opens, however it is started, and whether closed."""
    monkeypatch.setenv("CODE_RELEASE", str(release))
    env = load()
    return env.database_url.get_secret_value().rsplit("/", 1)[1], env.closed


def test_each_release_opens_its_own_database(two: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert opens(monkeypatch, 8) == ("code", False)
    assert opens(monkeypatch, 9) == ("code_2", True)  # nobody is served until it is confirmed
    with pytest.raises(volume.NotOurs):
        opens(monkeypatch, 10)
    assert run(two) == 1  # 10
    monkeypatch.setenv("CODE_RELEASE", "9")
    assert run(two) == 0 and set(volume.databases(two / "secrets")) == {8, 9}
    volume.confirm(two / "secrets", 9)
    assert opens(monkeypatch, 9) == ("code_2", False)
    with pytest.raises(volume.NotOurs, match="of release 9, and this is release 8"):
        opens(monkeypatch, 8)


def test_an_old_release_that_runs_again_makes_the_copy_void(
    two: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(two) == 0  # 8
    monkeypatch.setenv("CODE_RELEASE", "9")
    assert run(two) == 1 and "./site upgrade ARCHIVE" in capsys.readouterr().err
    assert volume.databases(two / "secrets") == {8: "code"}


def test_a_look_ahead_changes_nothing_the_site_reads(
    two: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (two / "data" / volume.RESERVE).touch()
    (two / "secrets" / "code_recovery_key").unlink()  # as one this release does not know
    before = held(two)
    monkeypatch.setenv("CODE_RELEASE", "10")
    folders = (two / "secrets", two / "data", two / "tls")
    assert prepare.main(*folders, looking=True) == 0
    after = held(two)
    assert after.pop("code_recovery_key") and after == before
    assert (two / "data" / volume.RESERVE).exists()
    monkeypatch.setenv("CODE_SIGN_UP", "maybe")
    assert prepare.main(*folders, looking=True) == 1 and "CODE_SIGN_UP" in capsys.readouterr().err


def test_the_room_kept_by_a_killed_upgrade_is_given_back(two: Path) -> None:
    (two / "data" / volume.RESERVE).touch()
    assert run(two) == 0 and not (two / "data" / volume.RESERVE).exists()


def test_the_program_that_copies_opens_no_data(two: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CODE_UPGRADING", "1")
    assert opens(monkeypatch, 10) == ("postgres", True)
