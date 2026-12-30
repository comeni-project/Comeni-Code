"""The environment is validated once, and only `CODE_*` variables count (spec P2.3)."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from code_api.config.env import Env, database_from_url, export_for_libraries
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
        "ALLOWED_HOSTS",
        "STATIC_ROOT",
        "CONTENT_ROOT",
        "WEB_ORIGIN",
        "SECURE_COOKIES",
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
        allowed_hosts=" code.example , localhost ,",
    )
    assert env.secret_key.get_secret_value() == KEY
    assert env.database_url.get_secret_value() == URL
    assert env.debug is True
    assert env.allowed_hosts == ["code.example", "localhost"]


def test_defaults_are_the_safe_ones(monkeypatch: pytest.MonkeyPatch) -> None:
    env = make_env(monkeypatch, secret_key=KEY, database_url=URL, redis_url=REDIS)
    assert env.debug is False
    assert env.allowed_hosts == []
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
    assert env.secure_cookies is False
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
    import os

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
