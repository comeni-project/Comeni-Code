"""What a site's first container makes before anything else starts (self-hosting part 7, I4, I5)."""

import os
import stat
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

from code_api.config import prepare
from code_api.config.env import load

MADE = ("code_secret_key", "code_settings_key", "postgres_password", "redis_password", "database")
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
    assert set(found) == {*MADE, "code_database_url", "code_redis_url", "redis.conf"}
    assert len({found[name] for name in MADE}) == 5 and len(found["code_secret_key"]) >= 50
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


@pytest.mark.parametrize("stops_after", range(5))
def test_one_that_was_stopped_is_finished_and_changes_nothing(
    site: Path, monkeypatch: pytest.MonkeyPatch, stops_after: int
) -> None:
    link, calls = os.link, 0

    def dies(source: Path, target: Path) -> None:
        nonlocal calls
        if calls == stops_after:
            raise KeyboardInterrupt
        calls += 1
        link(source, target)

    with monkeypatch.context() as patched, pytest.raises(KeyboardInterrupt):
        patched.setattr(os, "link", dies)
        run(site)
    before = {name: text for name, text in held(site).items() if name in MADE}
    assert len(before) == stops_after
    assert run(site) == 0
    after = held(site)
    assert before.items() <= after.items() and set(MADE) <= set(after)
    assert not [name for name in after if name.startswith(".")]  # nothing half written is left


def test_the_first_of_two_at_once_wins(site: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    link = os.link

    def late(source: Path, target: Path) -> None:
        Path(target).write_text(f"the other's {Path(target).name}" + "x" * 50)
        link(source, target)

    monkeypatch.setattr(os, "link", late)
    prepare.make(site / "secrets")
    assert held(site)["postgres_password"].startswith("the other's")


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


def test_who_reads_them_can(site: Path) -> None:
    """Postgres and Redis run as other users; the volume is only in our containers."""
    run(site)
    for path in (site / "secrets").iterdir():
        assert stat.S_IMODE(path.stat().st_mode) == 0o444, path.name


@pytest.mark.parametrize(
    ("name", "value", "said"),
    [
        ("CODE_WEB_ORIGIN", "code.example.org", "CODE_WEB_ORIGIN: must be like https://"),
        ("CODE_SIGN_UP", "open", "CODE_SMTP_HOST"),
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


def test_the_live_database_is_the_one_its_file_names(site: Path) -> None:
    """An upgrade names another; a later start must not go back (part 9)."""
    run(site)
    (site / "secrets" / "database").unlink()
    (site / "secrets" / "database").write_text("code_2")
    run(site)
    assert load().database_url.get_secret_value().endswith("@postgres:5432/code_2")
