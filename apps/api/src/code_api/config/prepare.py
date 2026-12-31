"""A site's first container (self-hosting part 7, I4, I5): the secrets it is missing, then a plain
word on its settings. Everything else waits for it.

    python -m code_api.config.prepare SECRETS DATA TLS

SECRETS is the volume the other containers read; DATA is Postgres', looked at and never
written; TLS is the folder of a certificate the institution brings."""

import os
import secrets
import sys
from collections.abc import Callable
from pathlib import Path

from cryptography.fernet import Fernet
from pydantic import ValidationError

from code_api.config.env import load

# Letters, digits, `-` and `_` only: they go into addresses and Redis' configuration as they are.
MADE: dict[str, Callable[[], str]] = {
    "code_secret_key": lambda: secrets.token_urlsafe(50),
    "code_settings_key": lambda: Fernet.generate_key().decode(),
    "postgres_password": lambda: secrets.token_urlsafe(32),
    "redis_password": lambda: secrets.token_urlsafe(32),
    "database": lambda: "code",  # which one is live; no secret, and only an upgrade changes it
}


# Each has one home, the volume. Typed in `.env`, one would outlive a restore that must change it,
# or name another database than the live one.
OURS = ("CODE_SECRET_KEY", "CODE_SETTINGS_KEY", "CODE_DATABASE_URL", "CODE_REDIS_URL")


class Lost(Exception):
    pass


def _whole(folder: Path, name: str, text: str) -> Path:
    """`text` in a file beside its name, on the disk, for whoever reads the volume."""
    path = folder / f".{name}.{os.getpid()}"
    with path.open("w", encoding="utf-8") as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())
    path.chmod(0o444)  # Postgres and Redis run as users of their own
    return path


def make(folder: Path) -> None:
    """Each secret that is missing. A name that is taken is never written: linking to it fails."""
    for left in folder.glob(".*"):
        left.unlink(missing_ok=True)
    for name, new in MADE.items():
        if (folder / name).exists():
            continue
        path = _whole(folder, name, new())
        try:
            os.link(path, folder / name)
        except FileExistsError:
            pass  # another run made it first
        finally:
            path.unlink(missing_ok=True)


def derive(folder: Path) -> None:
    """What the programs read, made from the secrets each time, so the two always agree."""
    postgres = (folder / "postgres_password").read_text(encoding="utf-8")
    redis = (folder / "redis_password").read_text(encoding="utf-8")
    database = (folder / "database").read_text(encoding="utf-8")
    for name, text in {
        "code_database_url": f"postgresql://code:{postgres}@postgres:5432/{database}",
        "code_redis_url": f"redis://:{redis}@redis:6379/0",
        # A broker holds nothing that must survive a restart.
        "redis.conf": f'save ""\nappendonly no\nrequirepass {redis}\n',
    }.items():
        _whole(folder, name, text).replace(folder / name)


def look(folder: Path, data: Path) -> None:
    """A database already there opens with its own secrets only: new ones would hide the loss."""
    missing = [name for name in MADE if not (folder / name).exists()]
    if missing and any(data.iterdir()):
        raise Lost(
            f"There is a database, and its secrets are gone: {', '.join(missing)}. New ones would "
            "not open it. Restore this site from a backup, or remove the database's volume to "
            "begin again without its people and their answers."
        )


def wrong_settings(tls: Path) -> list[str]:
    typed = [name for name in OURS if os.environ.get(name)]
    wrong = [f"{name}: this site keeps its own; take it out of .env" for name in typed]
    try:
        env = load()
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


def main(folder: Path, data: Path, tls: Path) -> int:
    try:
        look(folder, data)
    except Lost as why:
        print(why, file=sys.stderr)
        return 1
    make(folder)
    derive(folder)
    if wrong := wrong_settings(tls):
        print("Settings in .env that need you:", file=sys.stderr)
        for line in wrong:
            print(f"  {line.replace('Value error, ', '')}", file=sys.stderr)
        return 1
    print("The secrets are there and the settings are in order.")
    return 0


if __name__ == "__main__":
    sys.exit(main(*map(Path, sys.argv[1:])))
