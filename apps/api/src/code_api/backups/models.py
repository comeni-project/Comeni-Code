"""How this site's backups stand (self-hosting part 8, B5, B6): one row."""

import uuid

from django.db import models
from django.utils import timezone


class Backups(models.Model):
    # Marks this site's copies: another that writes to the same place is noticed by its own.
    site = models.UUIDField(default=uuid.uuid4)
    # When this site began, or took over from the one it was restored from.
    since = models.DateTimeField(default=timezone.now)
    set_up = models.BooleanField(default=False)
    copied_at = models.DateTimeField(null=True)
    copy_failed = models.TextField(blank=True, default="")
    read_at = models.DateTimeField(null=True)  # the newest copy, whole, from where it is kept
    read_failed = models.TextField(blank=True, default="")
    delete_failed = models.TextField(blank=True, default="")
    another_at = models.DateTimeField(null=True)  # another site's copy, newer than `since`

    @staticmethod
    def row() -> Backups:
        return Backups.objects.get_or_create(pk=1)[0]
