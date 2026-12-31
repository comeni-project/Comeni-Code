"""What an operator should know of the backups (self-hosting part 8, B6). Worked out from dates, so
a worker that is dead shows too."""

from collections.abc import Iterator
from datetime import datetime, timedelta

from django.conf import settings
from django.utils import timezone

from code_api.backups.models import Backups
from code_api.notices import Notice
from code_api.steps import Step

COPY_LATE = timedelta(hours=3)
READ_LATE = timedelta(days=2)


def notices() -> Iterator[Notice]:
    if not settings.CODE_RELEASE or settings.CODE_BACKUPS == "none":
        return  # development, or an institution that copies the server its own way
    row = Backups.row()
    if settings.CODE_BACKUPS is None or not row.set_up:
        yield Notice(says="This site has no backups. Set them up on the server: ./site backup")
        return
    if _late(row.copied_at or row.since, COPY_LATE):
        yield Notice(
            says=f"No backup was made since {_when(row.copied_at or row.since)}"
            + (f": {row.copy_failed}." if row.copy_failed else ". Is the worker running?")
        )
    if _late(row.read_at or row.since, READ_LATE) or row.read_failed:
        why = f": {row.read_failed}" if row.read_failed else ""
        yield Notice(says=f"The newest backup could not be read back{why}.")
    if row.another_at is not None:
        yield Notice(
            says="Another site writes its backups to the same place as this one. No old ones are "
            "deleted until it stops."
        )
    if row.delete_failed:
        yield Notice(says=f"Old backups could not be deleted: {row.delete_failed}.")


def steps() -> Iterator[Step]:
    if settings.CODE_RELEASE:  # a development checkout has none
        yield Step(
            says="Set up backups, on the server: ./site backup",
            done=settings.CODE_BACKUPS == "none"
            or (settings.CODE_BACKUPS is not None and Backups.row().set_up),
        )


def _late(last: datetime, after: timedelta) -> bool:
    """Or in the future: the clock was wrong then."""
    return not -after <= timezone.now() - last <= after


def _when(at: object) -> str:
    return f"{at:%-d %B, %H:%M}"
