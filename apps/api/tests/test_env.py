"""The environment is validated once, and only `CODE_*` variables count (spec P2.3)."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from places import FIXTURES
from pydantic import ValidationError

from code_api.config.env import EXAMPLE_KEY, Env, database_from_url, export_for_libraries
from code_api.config.landing import GitHubApp, github_app

KEY = "k" * 50
URL = "postgresql://code:code@localhost:5433/code"
REDIS = "redis://localhost:6380/0"


@pytest.fixture(autouse=True)
def _clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each test starts from no `CODE_*` variables, whatever the shell or `.env` holds."""
    for name in (
        "SECRET_KEY",
        "DATABASE_URL",
        "REDIS_URL",
        "DEBUG",
        "STATIC_ROOT",
        "CONTENT_ROOT",
        "CONTENT_PACKAGES",
        "WEB_ORIGIN",
        "GITHUB_CLIENT_ID",
        "GITHUB_CLIENT_SECRET",
        "SMTP_HOST",
        "SMTP_PORT",
        "SMTP_USER",
        "SMTP_PASSWORD",
        "EMAIL_FROM",
        "GITHUB_APP_ID",
        "GITHUB_APP_INSTALLATION_ID",
        "GITHUB_APP_PRIVATE_KEY",
        "CONTENT_REPOSITORY",
        "GITHUB_API_URL",
        "AI_MODEL",
        "AI_API_KEY",
        "AI_BASE_URL",
        "SETTINGS_KEY",
        "AI_CHATGPT_DIR",
    ):
        monkeypatch.delenv(f"CODE_{name}", raising=False)


def make_env(monkeypatch: pytest.MonkeyPatch, **values: str) -> Env:
    for name, value in values.items():
        monkeypatch.setenv(f"CODE_{name.upper()}", value)
    return Env(_env_file=None)


def test_reads_prefixed_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    env = make_env(
        monkeypatch,
        secret_key=KEY,
        database_url=URL,
        redis_url=REDIS,
        debug="true",
    )
    assert env.secret_key.get_secret_value() == KEY
    assert env.database_url.get_secret_value() == URL
    assert env.debug is True


def test_defaults_are_the_safe_ones(monkeypatch: pytest.MonkeyPatch) -> None:
    env = make_env(monkeypatch, secret_key=KEY, database_url=URL, redis_url=REDIS)
    assert env.debug is False
    assert env.content_root is None


def test_the_content_root_is_a_path(monkeypatch: pytest.MonkeyPatch) -> None:
    env = make_env(
        monkeypatch,
        secret_key=KEY,
        database_url=URL,
        redis_url=REDIS,
        content_root="../comeni-code-content",
    )
    assert env.content_root == Path("../comeni-code-content")


def test_ignores_unprefixed_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://other:other@elsewhere/other")
    with pytest.raises(ValidationError) as caught:
        make_env(monkeypatch, secret_key=KEY, redis_url=REDIS)
    assert "database_url" in str(caught.value)


def test_a_missing_variable_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValidationError) as caught:
        make_env(monkeypatch, database_url=URL, redis_url=REDIS)
    assert "secret_key" in str(caught.value)


def test_a_short_secret_key_is_refused_without_being_shown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ValidationError) as caught:
        make_env(monkeypatch, secret_key="too-short-to-be-a-key", database_url=URL, redis_url=REDIS)
    assert "secret_key" in str(caught.value)
    assert "too-short-to-be-a-key" not in str(caught.value)


def test_only_postgres_urls_are_accepted_and_none_is_shown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ValidationError) as caught:
        make_env(
            monkeypatch,
            secret_key=KEY,
            database_url="mysql://root:hunter2@db/code",
            redis_url=REDIS,
        )
    assert "must be a postgresql:// URL" in str(caught.value)
    assert "hunter2" not in str(caught.value)


def test_only_redis_urls_are_accepted_and_none_is_shown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ValidationError) as caught:
        make_env(
            monkeypatch,
            secret_key=KEY,
            database_url=URL,
            redis_url="http://user:hunter2@cache/0",
        )
    assert "must be a redis:// URL" in str(caught.value)
    assert "hunter2" not in str(caught.value)


def test_database_from_url() -> None:
    assert database_from_url("postgresql://code:p%40ss%2Fword@db.internal:6543/code_db") == {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": "code_db",
        "USER": "code",
        "PASSWORD": "p@ss/word",
        "HOST": "db.internal",
        "PORT": "6543",
        "OPTIONS": {"connect_timeout": 3},
    }


def test_database_from_url_without_port_or_password() -> None:
    database = database_from_url("postgres://code@localhost/code")
    assert (database["HOST"], database["PORT"], database["PASSWORD"]) == ("localhost", "", "")


def test_database_from_url_needs_a_database_name() -> None:
    with pytest.raises(ValueError, match="names no database"):
        database_from_url("postgresql://code:code@localhost:5433/")


# M4.3 (spec M4A.3): the settings accounts need, with safe defaults.


def test_account_settings_default_to_local_development(monkeypatch: pytest.MonkeyPatch) -> None:
    env = make_env(monkeypatch, secret_key=KEY, database_url=URL, redis_url=REDIS)
    assert env.web_origin == "http://127.0.0.1:5173"
    assert env.https is False
    assert env.github_client_id is None and env.github_client_secret is None
    assert env.smtp_host is None


def test_a_github_client_needs_both_halves(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValidationError) as caught:
        make_env(
            monkeypatch,
            secret_key=KEY,
            database_url=URL,
            redis_url=REDIS,
            github_client_id="Iv1.abc",
        )
    assert "set both CODE_GITHUB_CLIENT_ID and CODE_GITHUB_CLIENT_SECRET" in str(caught.value)


def test_the_web_origin_has_no_trailing_slash(monkeypatch: pytest.MonkeyPatch) -> None:
    env = make_env(
        monkeypatch,
        secret_key=KEY,
        database_url=URL,
        redis_url=REDIS,
        web_origin="https://code.example/",
        sign_up="closed",
    )
    assert env.web_origin == "https://code.example"


# ── Landing (M4.6 spec, M4L.4) ──────────────────────────────────────────────────────────────────

BASE = {"secret_key": KEY, "database_url": URL, "redis_url": REDIS}
PEM = "-----BEGIN PRIVATE KEY-----\\nabc\\n-----END PRIVATE KEY-----"


def test_landing_is_off_until_the_app_is_set(monkeypatch: pytest.MonkeyPatch) -> None:
    env = make_env(monkeypatch, **BASE)
    assert github_app(env) is None
    assert env.content_repository == "comeni-project/comeni-code-content"
    assert env.github_api_url == "https://api.github.com"


def test_the_app_is_read_whole(monkeypatch: pytest.MonkeyPatch) -> None:
    env = make_env(
        monkeypatch,
        **BASE,
        github_app_id="123",
        github_app_installation_id="456",
        github_app_private_key=PEM,
        github_api_url="http://127.0.0.1:9999/",
    )
    assert github_app(env) == GitHubApp(
        app_id="123",
        installation_id="456",
        # A key pasted on one line, with \n for its line breaks, reads as the PEM it is.
        private_key="-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----",
        repository="comeni-project/comeni-code-content",
        api_url="http://127.0.0.1:9999",
    )


def test_half_an_app_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValidationError, match="together, or none"):
        make_env(monkeypatch, **BASE, github_app_id="123")


@pytest.mark.parametrize("value", ["files", "https://example.org/x.tar.gz", "http://nas/x.tar.gz"])
def test_packages_come_from_an_address_or_by_hand(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    assert make_env(monkeypatch, **BASE, content_packages=value).content_packages == value


@pytest.mark.parametrize("value", ["file", "example.org/x", "file:///etc/passwd", "https://"])
def test_another_word_for_packages_is_refused(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    with pytest.raises(ValidationError, match="or `files`"):
        make_env(monkeypatch, **BASE, content_packages=value)


@pytest.mark.parametrize(
    "other",
    [
        {"content_root": "content"},
        {
            "github_app_id": "1",
            "github_app_installation_id": "2",
            "github_app_private_key": "k",
        },
    ],
    ids=["folder", "app"],
)
def test_a_site_has_one_source_of_content(
    monkeypatch: pytest.MonkeyPatch, other: dict[str, str]
) -> None:
    with pytest.raises(ValidationError, match="one source of content"):
        make_env(monkeypatch, **BASE, content_packages="files", **other)


def test_a_repository_is_owner_slash_name(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValidationError, match="owner/name"):
        make_env(monkeypatch, **BASE, content_repository="comeni-code-content")


def test_the_ai_settings_read_and_empty_is_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    """M5.1 spec, M5G.3: CODE_AI_* and CODE_SETTINGS_KEY; an empty variable is unset."""
    base = {"secret_key": KEY, "database_url": URL, "redis_url": REDIS}
    env = make_env(monkeypatch, **base)
    assert (env.ai_model, env.ai_api_key, env.ai_base_url) == (None, None, None)
    assert (env.settings_key, env.ai_chatgpt_dir) == (None, None)
    env = make_env(
        monkeypatch,
        **base,
        ai_model="ollama_chat/qwen2.5:7b",
        ai_api_key="",
        ai_base_url="http://ollama:11434",
        settings_key="",
        ai_chatgpt_dir="/var/lib/code/chatgpt",
    )
    assert env.ai_model == "ollama_chat/qwen2.5:7b"
    assert env.ai_api_key is None and env.settings_key is None
    assert env.ai_base_url == "http://ollama:11434"
    assert env.ai_chatgpt_dir == Path("/var/lib/code/chatgpt")


def test_the_chatgpt_folder_is_handed_to_litellm(monkeypatch: pytest.MonkeyPatch) -> None:
    """M5G.4: LiteLLM reads CHATGPT_TOKEN_DIR; Code sets it from CODE_AI_CHATGPT_DIR, once."""
    base = {"secret_key": KEY, "database_url": URL, "redis_url": REDIS}
    monkeypatch.delenv("CHATGPT_TOKEN_DIR", raising=False)
    export_for_libraries(make_env(monkeypatch, **base))
    assert "CHATGPT_TOKEN_DIR" not in os.environ
    export_for_libraries(make_env(monkeypatch, **base, ai_chatgpt_dir="/tmp/chatgpt"))
    assert os.environ["CHATGPT_TOKEN_DIR"] == "/tmp/chatgpt"


def test_the_settings_key_is_a_fernet_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """#454: a malformed key would fail every call site's resolve, so it fails at start."""
    base = {"secret_key": KEY, "database_url": URL, "redis_url": REDIS}
    with pytest.raises(ValidationError, match="Fernet"):
        make_env(monkeypatch, **base, settings_key="not-a-key")


def test_a_blank_setting_is_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    """#612: every optional setting left blank is off, and a blank number keeps its default."""
    names = [
        *("content_root", "github_client_id", "github_client_secret", "smtp_host", "smtp_port"),
        *("smtp_password", "github_app_id", "github_app_installation_id"),
        *("github_app_private_key", "trusted_proxy_count", "web_origin"),
    ]
    env = make_env(monkeypatch, **BASE, **dict.fromkeys(names, ""))
    fresh = Env.model_fields
    for name in names:
        assert getattr(env, name) == fresh[name].default, name


def test_a_blank_required_setting_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValidationError, match="secret_key"):
        make_env(monkeypatch, **(BASE | {"secret_key": ""}))


# ── One address (self-hosting part 1, H1 and H2) ────────────────────────────────────────────────


def at(monkeypatch: pytest.MonkeyPatch, origin: str, **values: str) -> Env:
    closed = {"sign_up": "closed"}  # an address with no mail must be (part 5, A4)
    return make_env(monkeypatch, **(BASE | closed | {"web_origin": origin} | values))


def test_open_sign_up_needs_mail_off_this_computer(monkeypatch: pytest.MonkeyPatch) -> None:
    lab = "https://lab.example"
    with pytest.raises(ValidationError, match="CODE_SIGN_UP=closed"):
        at(monkeypatch, lab, sign_up="open")
    assert not at(monkeypatch, lab).mail
    assert at(monkeypatch, "http://127.0.0.1:8090", sign_up="open").mail
    assert at(monkeypatch, lab, sign_up="open", smtp_host="relay").mail


@pytest.mark.parametrize(
    ("origin", "kept", "host", "https"),
    [
        ("https://lab.example", "https://lab.example", "lab.example", True),
        ("https://lab.example:8443", "https://lab.example:8443", "lab.example", True),
        ("https://Lab.Example/", "https://lab.example", "lab.example", True),
        ("https://lab.example:443", "https://lab.example", "lab.example", True),
        ("http://127.0.0.1:8090", "http://127.0.0.1:8090", "127.0.0.1", False),
        ("http://[::1]:8090", "http://[::1]:8090", "[::1]", False),
    ],
)
def test_the_address_is_worked_out_from_the_origin(
    monkeypatch: pytest.MonkeyPatch, origin: str, kept: str, host: str, https: bool
) -> None:
    env = at(monkeypatch, origin)
    assert (env.web_origin, env.https) == (kept, https)
    # This computer's names too: the health check inside the container asks by them.
    assert env.allowed_hosts == list(dict.fromkeys([host, "localhost", "127.0.0.1"]))


ORIGINS = json.loads((FIXTURES / "origins.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("origin", ORIGINS["taken"])
def test_an_origin_nginx_takes_is_taken_here(monkeypatch: pytest.MonkeyPatch, origin: str) -> None:
    assert at(monkeypatch, origin).web_origin.startswith(("http://", "https://"))


@pytest.mark.parametrize("origin", ORIGINS["refused"])
def test_an_origin_is_a_scheme_a_host_and_a_port(
    monkeypatch: pytest.MonkeyPatch, origin: str
) -> None:
    with pytest.raises(ValidationError, match="must be like https://code.example.org"):
        at(monkeypatch, origin)


@pytest.mark.parametrize("unsafe", [{"secret_key": EXAMPLE_KEY}, {"debug": "true"}])
def test_development_values_are_refused_off_this_computer(
    monkeypatch: pytest.MonkeyPatch, unsafe: dict[str, str]
) -> None:
    for here in ("http://localhost:5173", "http://127.0.0.1:8090", "http://[::1]"):
        at(monkeypatch, here, **unsafe)
    with pytest.raises(ValidationError) as caught:
        at(monkeypatch, "https://lab.example", **unsafe)
    assert f"CODE_{next(iter(unsafe)).upper()}" in str(caught.value)
    assert EXAMPLE_KEY not in str(caught.value)


def test_the_example_key_is_the_examples() -> None:
    example = (Path(__file__).parents[3] / ".env.example").read_text(encoding="utf-8")
    assert f"CODE_SECRET_KEY={EXAMPLE_KEY}\n" in example


@pytest.mark.parametrize("value", ["starttls", "tls", "none"])
def test_mail_says_how_it_is_protected(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    assert make_env(monkeypatch, **BASE).smtp_security == "starttls"
    assert make_env(monkeypatch, **BASE, smtp_security=value).smtp_security == value
    with pytest.raises(ValidationError, match="smtp_security"):
        make_env(monkeypatch, **BASE, smtp_security="ssl")


def test_starting_asks_nobody_for_a_price_list() -> None:
    """#640: LiteLLM downloads one as it is imported, and an API that could not reach it died."""
    ran = subprocess.run(
        [sys.executable, "-c", DEAF],
        env={"PATH": os.environ["PATH"]} | {f"CODE_{k.upper()}": v for k, v in BASE.items()},
        cwd=Path(__file__).parents[3],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ran.returncode == 0, ran.stderr[-2000:]
    assert ran.stdout.strip() == "[]"


# Loads the settings as every process does, then LiteLLM, noting each address looked up.
DEAF = """
import socket
asked = []
def refuse(host, *rest, **more):
    asked.append(host)
    raise OSError("no network")
socket.getaddrinfo = refuse
import sys
sys.path.insert(0, "apps/api/src")
import code_api.config.settings
import litellm
print(asked)
"""


@pytest.mark.parametrize("value", ["b2:bucket  with B2_ACCOUNT_ID", "rest:https://u:S3%RET@h/"])
def test_an_address_restic_would_misread_is_refused_unrepeated(value: str) -> None:
    with pytest.raises(ValueError, match="CODE_BACKUPS|backups") as refused:
        Env(backups=value)
    assert "S3" not in str(refused.value)
