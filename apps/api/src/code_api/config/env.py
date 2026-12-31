"""The environment, read and validated once (M0 part 2 spec, P2.3).

This is the only module that reads environment variables. Every name starts with `CODE_`, so a
developer's shell cannot leak another project's `DATABASE_URL` into Code.
"""

import os
import re
from pathlib import Path
from typing import Any, Literal, Self
from urllib.parse import unquote, urlsplit

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from code_api.config import volume
from code_api.config.limits import RUN_BY
from code_api.config.providers import PROVIDERS

# `.env.example`'s key, which anyone can read: refused wherever anyone else can reach the site.
EXAMPLE_KEY = "insecure-local-development-key-never-use-this-anywhere-else-000000"
THIS_COMPUTER = ("localhost", "127.0.0.1", "[::1]")
# `ops/nginx/servers.sh` reads the same address by the same pattern; tests/fixtures/origins.json
# holds what both must take and refuse.
_ORIGIN = re.compile(
    r"(https?)://([a-z0-9_-]+(?:\.[a-z0-9_-]+)*|\[[0-9a-f:.]+\])(?::([1-9][0-9]{0,4}))?/?"
)
# Those restic reaches with nothing but variables: no key file, no program beside it.
REACHED = ("s3:", "azure:", "b2:", "rest:")
_DEFAULT_PORT = {"http": "80", "https": "443"}


# Where our own lessons are published; `ops/release/build.sh` reads this line.
PUBLISHED = "https://github.com/comeni-project/comeni-code-packages/releases/latest/download/comeni-code-content.tar.gz"  # noqa: E501


class Env(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CODE_",
        # Relative to the working directory: commands run from the repository root.
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        # `CODE_SMTP_HOST=` left blank is unset, as every other blank setting is (#612).
        env_ignore_empty=True,
        # A rejected value is never echoed: it may be the secret key or a database password.
        hide_input_in_errors=True,
    )

    secret_key: SecretStr = Field(min_length=50)
    database_url: SecretStr
    redis_url: SecretStr
    debug: bool = False
    # Which release this is, set in its image (self-hosting part 6, L2); 0 is development.
    release: int = Field(0, ge=0)
    # Where collectstatic writes; relative paths are from the working directory (the repo root).
    static_root: Path = Path(".run/static")
    # The content folder `manage.py rebuild_index` reads (M1 part 6 spec, M1P6.2). Optional: only
    # the command needs a content checkout, so the API, worker and beat start without one.
    content_root: Path | None = None
    # Published content (self-hosting part 4, P5): the address of the newest package, or `files`
    # for those given by hand. A site that has it shows published versions and offers no writing.
    content_packages: str | None = None
    # What a site does until somebody chooses (settings 3, L2).
    content_default: Literal["here", "published"] = "here"
    # The site's one address, as a browser shows it (self-hosting part 1, H1): a scheme, a host and
    # an optional port. The hosts Django answers, the scheme of a link and Secure cookies follow it.
    web_origin: str = "http://127.0.0.1:5173"
    # Who runs this site and how to reach them, in the operator's words (self-hosting part 7, I9).
    run_by: str | None = Field(None, max_length=RUN_BY)
    # A restored site that nobody has opened yet (part 8, B8): it answers nothing, sends nothing.
    closed: bool = False
    # Where backups are kept (part 8, B3): `folder` for ./backups, `none`, or restic's own address,
    # whose credentials are restic's own variables. The recovery key opens them.
    backups: str | None = None
    recovery_key: SecretStr | None = None
    # GitHub sign-in is off unless both halves of an OAuth client are set.
    github_client_id: str | None = None
    github_client_secret: SecretStr | None = None
    # The proxies in front of the API, so every rate limit finds the client (M8.1 D1, #611).
    trusted_proxy_count: int = 1
    # Without a host, mail goes to the console on this computer and nowhere on a real address.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: SecretStr | None = None
    # How the relay is spoken to: port 587 is `starttls`, 465 `tls`, a plain internal one `none`.
    smtp_security: Literal["starttls", "tls", "none"] = "starttls"
    # Who may make an account (self-hosting part 5, A4): anyone, or only those an operator adds.
    # Not set, the Settings page says; so it is for mail and GitHub sign-in (settings 2, P1).
    sign_up: Literal["open", "closed"] | None = None
    email_from: str = "Comeni Code <noreply@localhost>"
    # Landing (M4.6 spec, M4L.4): the GitHub App Studio lands as. Off unless all three are set.
    github_app_id: str | None = None
    github_app_installation_id: str | None = None
    github_app_private_key: SecretStr | None = None
    content_repository: str = "comeni-project/comeni-code-content"
    github_api_url: str = "https://api.github.com"
    # AI (M5.1 spec, M5G.3, M5G.4). `.env`'s model, key and endpoint appear locked on the AI page;
    # the settings key encrypts the page's stored keys; the ChatGPT folder holds the plan's token,
    # shared by the API and the worker. Each is optional: with none, no model is ever called.
    ai_model: str | None = None
    ai_api_key: SecretStr | None = None
    ai_base_url: str | None = None
    settings_key: SecretStr | None = None
    ai_chatgpt_dir: Path | None = None

    @field_validator("settings_key")
    @classmethod
    def _a_fernet_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            try:
                Fernet(value.get_secret_value())
            except ValueError, TypeError:
                raise ValueError(
                    "must be a Fernet key: urlsafe base64 of 32 bytes (Fernet.generate_key())"
                ) from None
        return value

    @field_validator("database_url")
    @classmethod
    def _postgres_only(cls, value: SecretStr) -> SecretStr:
        scheme = urlsplit(value.get_secret_value()).scheme
        if scheme not in {"postgres", "postgresql"}:
            raise ValueError("must be a postgresql:// URL")
        return value

    @field_validator("redis_url")
    @classmethod
    def _redis_only(cls, value: SecretStr) -> SecretStr:
        if urlsplit(value.get_secret_value()).scheme not in {"redis", "rediss"}:
            raise ValueError("must be a redis:// URL")
        return value

    @field_validator("web_origin")
    @classmethod
    def _an_origin(cls, value: str) -> str:
        """As a browser writes an `Origin`: lower case, and no port its scheme already means."""
        found = _ORIGIN.fullmatch(value.lower())
        if found is None or int(found[3] or 0) > 65535:
            raise ValueError("must be like https://code.example.org, with a port if it needs one")
        scheme, host, port = found.groups()
        shown = "" if port in (None, _DEFAULT_PORT[scheme]) else f":{port}"
        return f"{scheme}://{host}{shown}"

    @property
    def https(self) -> bool:
        return self.web_origin.startswith("https://")

    @property
    def web_host(self) -> str:
        """The origin's host, an IPv6 one in its brackets, as Django compares it."""
        return _host(self.web_origin)

    @property
    def allowed_hosts(self) -> list[str]:
        """The site's, and this computer's: the container's own health check asks by it."""
        return list(dict.fromkeys([self.web_host, "localhost", "127.0.0.1"]))

    @model_validator(mode="after")
    def _development_stays_here(self) -> Self:
        if on_this_computer(self.web_origin):
            return self
        if self.secret_key.get_secret_value() == EXAMPLE_KEY:
            raise ValueError(
                "CODE_SECRET_KEY is the example's, which anyone can read; make a new one: "
                "python -c 'import secrets; print(secrets.token_urlsafe(50))'"
            )
        if self.debug:
            raise ValueError("CODE_DEBUG=true shows settings to visitors; set it to false")
        return self

    @model_validator(mode="after")
    def _providers_in_pairs(self) -> Self:
        for provider in PROVIDERS:
            if (getattr(self, provider.client_id) is None) != (
                getattr(self, provider.secret) is None
            ):
                first, second = provider.client_id.upper(), provider.secret.upper()
                raise ValueError(f"set both CODE_{first} and CODE_{second}, or neither")
        return self

    @field_validator("content_packages")
    @classmethod
    def _an_address_or_files(cls, value: str | None) -> str | None:
        if value is None or value == "files" or is_package_address(value):
            return value
        raise ValueError("must be a package's http or https address, or `files`")

    @field_validator("backups")
    @classmethod
    def _a_place_we_can_reach(cls, value: str | None) -> str | None:
        if value is None or value in ("folder", "none"):
            return value
        # restic would read a note after it as part of the address, and repeat a password it cannot.
        if re.search(r"\s|%(?![0-9A-Fa-f]{2})", value):
            raise ValueError("must hold no space, and a % in its password written as %25")
        if value.startswith(REACHED):
            return value
        raise ValueError(f"must be folder, none, or an address that starts with {_either(REACHED)}")

    @model_validator(mode="after")
    def _one_source_of_content(self) -> Self:
        if self.content_packages is not None:
            for other in ("github_app_id", "content_root"):
                if getattr(self, other) is not None:
                    raise ValueError(
                        f"set CODE_CONTENT_PACKAGES or CODE_{other.upper()}, not both: a site has "
                        "one source of content"
                    )
        return self

    @field_validator("github_api_url")
    @classmethod
    def _api_without_slash(cls, value: str) -> str:
        return value.rstrip("/")

    @field_validator("content_repository")
    @classmethod
    def _owner_slash_name(cls, value: str) -> str:
        if re.fullmatch(r"[\w.-]+/[\w.-]+", value) is None:
            raise ValueError("must be owner/name")
        return value

    @model_validator(mode="after")
    def _app_whole(self) -> Self:
        parts = (self.github_app_id, self.github_app_installation_id, self.github_app_private_key)
        if any(part is not None for part in parts) and None in parts:
            raise ValueError(
                "set CODE_GITHUB_APP_ID, CODE_GITHUB_APP_INSTALLATION_ID and "
                "CODE_GITHUB_APP_PRIVATE_KEY together, or none"
            )
        return self


def _host(origin: str) -> str:
    return re.sub(r":\d+$", "", origin.split("://", 1)[1])


def is_package_address(value: str) -> bool:
    return re.fullmatch(r"https?://[^\s/]+/\S+", value) is not None


def on_this_computer(origin: str) -> bool:
    """Whether only this computer reaches the site: then its log is where mail is read."""
    return _host(origin) in THIS_COMPUTER


def _either(names: tuple[str, ...]) -> str:
    return ", ".join(names[:-1]) + f" or {names[-1]}"


def load(*, database: str | None = None) -> Env:
    """The settings, with those a site's `prepare` keeps as files (self-hosting part 7, I4) where
    `CODE_SECRETS_DIR` names their folder. A variable wins over a file. The database is the one of
    this very release, or `database` (part 9, U1); without one there are no settings."""
    folder = secrets_dir()
    if folder is None:
        return Env(_secrets_dir=None)
    kept: dict[str, Any] = {}
    if not os.environ.get("CODE_DATABASE_URL"):
        # Beside a site of another release, a program that makes the copy opens none of its data.
        copying = "postgres" if os.environ.get("CODE_UPGRADING") else None
        name = database or copying or volume.live(folder, release())
        kept["database_url"] = volume.database_url(folder, name)
    if not os.environ.get("CODE_REDIS_URL"):
        kept["redis_url"] = volume.redis_url(folder)
    if not os.environ.get("CODE_CLOSED"):
        kept["closed"] = volume.upgrading(folder, release()) or (
            release() in volume.databases(folder) and volume.closed(folder, release()) is not None
        )
    return Env(_secrets_dir=folder, **kept)


def release() -> int:
    """This image's own number, which says whose database a program opens."""
    return int(os.environ.get("CODE_RELEASE") or 0)


def secrets_dir() -> Path | None:
    """The volume a site's containers share; None where the settings are typed."""
    given = os.environ.get("CODE_SECRETS_DIR")
    return Path(given) if given else None


def for_a_program(**more: str) -> dict[str, str]:
    """The environment of a program we start, which may read its own from `.env` (restic's
    credentials are its own variables)."""
    return dict(os.environ) | more


def database_from_url(url: str) -> dict[str, Any]:
    """Django's `DATABASES["default"]` for a `postgresql://user:pass@host:port/name` URL."""
    parts = urlsplit(url)
    name = unquote(parts.path.lstrip("/"))
    if not name:
        raise ValueError("the database URL names no database")
    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": name,
        "USER": unquote(parts.username or ""),
        "PASSWORD": unquote(parts.password or ""),
        "HOST": parts.hostname or "",
        "PORT": str(parts.port or ""),
        # A dead database must fail fast, so /api/health answers 503 instead of hanging.
        "OPTIONS": {"connect_timeout": 3},
    }


def export_for_libraries(env: Env) -> None:
    """The one place Code writes a library's variables (M5G.4), both LiteLLM's: its ChatGPT token
    folder is `CODE_AI_CHATGPT_DIR`, and its price list is the one it ships with. It would download
    another each time it is imported, and a start that could not reach GitHub died of it (#640)."""
    os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    if env.ai_chatgpt_dir is not None:
        os.environ["CHATGPT_TOKEN_DIR"] = str(env.ai_chatgpt_dir)
