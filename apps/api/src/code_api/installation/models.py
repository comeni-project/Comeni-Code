"""The values kept for this site, one row for each setting changed on the page (settings 1, S2)."""

from django.conf import settings
from django.db import models


class Kept(models.Model):
    key = models.TextField(primary_key=True)  # its option's
    value = models.TextField()
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    changed_at = models.DateTimeField(auto_now=True)
