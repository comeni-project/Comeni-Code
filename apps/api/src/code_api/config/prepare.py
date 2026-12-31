"""A site's first container (self-hosting part 7, I4, I5): the secrets it is missing, then a plain
word on its settings. Everything else waits for it.

    python -m code_api.config.prepare [--look] SECRETS DATA TLS

SECRETS is the volume the other containers read; DATA is Postgres', where only our own reserve is
ever deleted; TLS is the folder of a certificate the institution brings. With `--look` it is a
release that is not installed yet (part 9, U3): it says what is wrong and changes nothing that the
site in use reads."""

import os
import secrets
import sys
from collections.abc import Callable
from pathlib import Path

from cryptography.fernet import Fernet
from pydantic import ValidationError

from code_api.config import volume
from code_api.config.env import load, release

# Letters, digits, `-` and `_` only: they go into addresses and Redis' configuration as they are.
MADE: dict[str, Callable[[], str]] = {
    "code_secret_key": lambda: secrets.token_urlsafe(50),
    "code_settings_key": lambda: Fernet.generate_key().decode(),
    "postgres_password": lambda: secrets.token_urlsafe(32),
    "redis_password": lambda: secrets.token_urlsafe(32),
    volume.DATABASES: lambda: volume.first(release()),  # which is whose: no secret
    "code_recovery_key": lambda: secrets.token_urlsafe(32),  # opens this site's backups
}
# Those a database already there was made with. The rest can be made anew beside it: a release may
# bring another, and a site from before it must still start.
OPENS = ("code_secret_key", "code_settings_key", "postgres_password", volume.DATABASES)


# Each has one home, the volume. Typed in `.env`, one would outlive a restore that must change it,
# or name another database than the live one.
OURS = (
    "CODE_SECRET_KEY",
    "CODE_SETTINGS_KEY",
    "CODE_DATABASE_URL",
    "CODE_REDIS_URL",
    "CODE_CLOSED",
    "CODE_RECOVERY_KEY",
)


class Lost(Exception):
    pass


def make(folder: Path) -> None:
    """Each secret that is missing. One that is there is never written again."""
    for left in folder.glob(".*"):  # by a run that was killed
        left.unlink()
    for name, new in MADE.items():
        if not (folder / name).exists():
            volume.write(folder, name, new())


def look(folder: Path, data: Path) -> None:
    """A database already there opens with its own secrets only: new ones would hide the loss. An
    empty volume holds only the database Postgres is about to make, whatever was live before."""
    if not any(data.iterdir()):
        (folder / volume.DATABASES).unlink(missing_ok=True)
        return
    missing = [name for name in OPENS if not (folder / name).exists()]
    if missing:
        raise Lost(
            f"There is a database, and its secrets are gone: {', '.join(missing)}. New ones would "
            "not open it. To begin again without its people and their answers: docker compose "
            "down, docker volume rm comeni-code-site_postgres-data, docker compose up -d --wait."
        )


def wrong_settings(tls: Path, database: str | None = None) -> list[str]:
    typed = [name for name in OURS if os.environ.get(name)]
    wrong = [f"{name}: this site keeps its own; take it out of .env" for name in typed]
    try:
        env = load(database=database)
    except ValidationError as error:
        return wrong + [
            f"CODE_{str(one['loc'][0]).upper()}: {one['msg']}" if one["loc"] else one["msg"]
            for one in error.errors(include_input=False, include_url=False)
        ]
    # What the web container reads (ops/nginx/servers.sh), said here before it fails there.
    how = os.environ.get("CODE_TLS", "")
    if how not in ("", "auto", "files"):
        wrong.append("CODE_TLS: must be auto, files or blank")
    elif how and not env.https:
        wrong.append(f"CODE_TLS: {how} serves HTTPS, so CODE_WEB_ORIGIN must start with https://")
    elif how == "files":
        wrong += [
            f"CODE_TLS: files needs tls/{name}"
            for name in ("fullchain.pem", "privkey.pem")
            if not (tls / name).is_file()
        ]
    return wrong


def main(folder: Path, data: Path, tls: Path, *, looking: bool = False) -> int:
    try:
        with volume.locked(folder):
            if not looking:
                # Of an upgrade that was killed: on a full disk Postgres cannot start until it goes.
                (data / volume.RESERVE).unlink(missing_ok=True)
            look(folder, data)
            make(folder)
            if not looking:
                volume.live(folder, release())
                volume.forget_newer(folder, release())
                volume.write_redis(folder)
    except (Lost, volume.NotOurs) as why:
        print(why, file=sys.stderr)
        return 1
    if wrong := wrong_settings(tls, volume.FIRST if looking else None):
        print("Settings in .env that need you:", file=sys.stderr)
        for line in wrong:
            print(f"  {line.replace('Value error, ', '')}", file=sys.stderr)
        return 1
    print("The secrets are there and the settings are in order.")
    return 0


if __name__ == "__main__":
    given = [each for each in sys.argv[1:] if each != "--look"]
    sys.exit(main(*map(Path, given), looking="--look" in sys.argv))
