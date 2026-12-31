"""Making copies, reading them back and deleting old ones (self-hosting part 8, B4, B5)."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from datetime import datetime, timedelta

from celery import shared_task
from django.conf import settings
from django.db import connection
from django.utils import timezone

from code_api.backups import _restic
from code_api.backups._restic import Failed
from code_api.backups.models import Backups

log = logging.getLogger(__name__)

_LOCK = 0xBAC0
AN_HOUR = timedelta(minutes=50)  # an hour, and a start a little early
A_DAY = timedelta(hours=23)
STILL_WRITES = timedelta(hours=3)  # another site whose newest copy is no older
PARTS = 30  # of all that is kept, one is read each day


@contextmanager
def alone() -> Iterator[bool]:
    """Whether this run is the only one; Postgres lets go of the lock if it is killed."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [_LOCK])
        found = cursor.fetchone()
        mine = bool(found and found[0])
        try:
            yield mine
        finally:
            if mine:
                cursor.execute("SELECT pg_advisory_unlock(%s)", [_LOCK])


def _due(last: datetime | None, every: timedelta) -> bool:
    """Also when the last is in the future: the clock was wrong then."""
    return last is None or not timedelta(0) <= timezone.now() - last <= every


@shared_task(name="code_api.backups._copies.hourly")
def hourly() -> None:
    """A copy if the last is an hour old, and each day the reading back. It never makes the place
    they are kept: one that is not there is a disk that is not mounted."""
    row = Backups.row()
    if _restic.where() is None or not row.set_up:
        return
    if _due(row.copied_at, AN_HOUR):
        make()


def make(*, whole: bool = False) -> Backups | None:
    """One copy; then, once a day or when `whole`, the newest read back and old ones deleted.
    Returns how it went, which the notices say; None when another run is at it."""
    row = Backups.row()
    with alone() as mine:
        if not mine:
            log.info("backups: a run is still going")
            return None
        started = timezone.now()
        try:
            _copy(row)
            row.copied_at, row.copy_failed = started, ""
        except Failed as why:
            log.warning("backups: no copy: %s", why)
            row.copy_failed = str(why)
        row.save()
        if not row.copy_failed and (whole or _due(row.read_at, A_DAY)):
            _read_back(row)
            _delete(row)
            row.save()
    return row


def _copy(row: Backups) -> None:
    # First, and soon: an address that does not answer must not hold a worker for the long limit.
    others = [each.at for each in _restic.copies() if each.tags.get("site") != str(row.site)]
    lately = max(row.since, timezone.now() - STILL_WRITES)
    row.another_at = next((at for at in others if at > lately), None)
    with suppress(Failed):  # a place that lets nothing be deleted; `_delete` says so
        _restic.unlock()
    name = settings.DATABASES["default"]["NAME"]
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_database_size(%s)", [name])
        found = cursor.fetchone()
    assert found is not None
    # Read later from the copy itself: which release can restore it, and how much room it needs.
    tags = {"site": str(row.site), "release": str(settings.CODE_RELEASE), "size": str(found[0])}
    _restic.copy(name, tags)


def _read_back(row: Backups) -> None:
    try:
        now = timezone.now()
        ours = [each for each in _restic.copies() if each.tags.get("site") == str(row.site)]
        newest = min(ours, key=lambda each: abs(now - each.at))  # whatever a wrong clock dated
        _restic.pour(newest.id, ["-f", "/dev/null"])
        _restic.check(timezone.now().toordinal() % PARTS + 1, PARTS)
        row.read_at, row.read_failed = timezone.now(), ""
    except Failed as why:
        log.warning("backups: not read back: %s", why)
        row.read_failed = str(why)


def _delete(row: Backups) -> None:
    if row.another_at is not None or row.read_failed:
        return  # old copies are all there is until this is looked at
    try:
        _restic.unlock()
        _restic.forget()
        row.delete_failed = ""
    except Failed as why:
        log.warning("backups: old copies stay: %s", why)
        row.delete_failed = str(why)
