"""A job: one model run, whatever asked for it (part 9 spec, J4). Its subject (a proposal, an
import, a bundle, a turn, a request) points to it; it never points to its subject, so every link is
checked by the database."""

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Job(models.Model):
    class State(models.TextChoices):
        QUEUED = "queued"  # asked for; a worker has not taken it
        RUNNING = "running"  # a worker took it
        SUCCEEDED = "succeeded"  # it answered, and its answer is stored with its subject
        REFUSED = "refused"  # it ran, and the answer cannot be used: the model or a check said no
        FAILED = "failed"  # it could not run, or raised
        STUCK = "stuck"  # past its deadline: no worker finished it
        CANCELLED = "cancelled"  # a person stopped it

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    kind = models.CharField(max_length=32)
    state = models.CharField(max_length=16, choices=State.choices, default=State.QUEUED)
    code = models.CharField(max_length=6, blank=True)
    detail = models.TextField(blank=True)
    attempt = models.PositiveSmallIntegerField(default=1)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    started_at = models.DateTimeField(null=True)
    deadline_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True)

    class Meta:
        indexes = [models.Index(fields=["state", "deadline_at"], name="jobs_unfinished")]

    def __str__(self) -> str:
        return f"{self.kind} job {self.public_id} ({self.state})"
