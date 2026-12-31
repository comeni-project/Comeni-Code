"""An upgrade (self-hosting part 9): the live database copied for a newer release, which is closed
until it is confirmed. Run by the new release's image, beside the site that runs."""

from pathlib import Path

from django.conf import settings
from django.db import DatabaseError

from code_api import site
from code_api.backups import _restore
from code_api.backups._restore import CannotRestore
from code_api.config import volume
from code_api.content import services as content


def refuse_early(data: Path) -> int:
    """What can be known while the site runs; the release it runs."""
    folder, new = _restore.folder(), settings.CODE_RELEASE
    now = max(volume.databases(folder))
    if new == now:
        raise CannotRestore(f"This site already runs release {now}.")
    if new < now:
        raise CannotRestore(f"This site runs release {now}, which is newer than release {new}.")
    if volume.closed(folder, now) is not None:
        raise CannotRestore("A restored site waits to be opened: ./site open, or undo it, first.")
    _restore.refuse_without_room(2 * _size(volume.live(folder, now)), data)
    return now


def _size(database: str) -> int:
    ((size,),) = _restore.postgres(f"SELECT pg_database_size('{database}')")
    return int(size)


def copy(package: Path, data: Path) -> None:
    """The live database, whole, in one of its own: brought to this release, shown the lessons it
    came with, and given to it. The programs that write to the live one are stopped."""
    folder = _restore.folder()
    refuse_early(data)
    _restore.drop_leftovers()
    live = volume.live(folder, max(volume.databases(folder)))
    # Killed, this must end the copying too: nobody can connect to the live database meanwhile.
    _restore.postgres("SET client_connection_check_interval = '1s'")
    # Of a person's own `psql`, or a program that watches: Postgres copies none that is in use.
    _restore.postgres(
        f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{live}'"
    )
    # By files: by its log, which is Postgres' default, a full disk stops the server.
    start = f'CREATE DATABASE "{{name}}" TEMPLATE "{live}" STRATEGY file_copy'
    with _restore.filled(data, start) as name:
        _restore.manage(name, "migrate", "--noinput")
        _restore.manage(name, "first_content", str(package))
    volume.arm(folder, settings.CODE_RELEASE, name)


def confirm() -> None:
    """This release is well: the site is its own from here."""
    if not site.authoring() and not content.explore():
        raise CannotRestore("The new release shows no lessons.")
    volume.confirm(_restore.folder(), settings.CODE_RELEASE)


def tidy() -> None:
    """The databases no release has any more. The site is whole with them there."""
    try:
        _restore.drop_leftovers()
    except DatabaseError as why:
        raise CannotRestore(f"A database nobody uses is still there: {why}") from None
