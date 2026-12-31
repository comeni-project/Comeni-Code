"""The site opened after a restore (self-hosting part 8, B9)."""

from django.conf import settings
from django.contrib.sessions.models import Session
from django.utils import timezone

from code_api.backups import _restic, _restore
from code_api.backups.models import Backups
from code_api.config import volume


def open_now() -> None:
    """This machine is the real one: its copies are its own from here, its links and sessions new,
    and the database before it goes."""
    Session.objects.all().delete()
    Backups.objects.all().delete()
    Backups.objects.create(pk=1, since=timezone.now(), set_up=_restic.where() is not None)
    volume.reopen(_restore.folder(), settings.CODE_RELEASE)
    _restore.drop_leftovers()
