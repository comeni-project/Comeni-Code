"""Connecting text over a route, and named tracks (M7)."""

import uuid
from typing import ClassVar

from django.conf import settings
from django.db import models
from django.utils import timezone

from code_api.jobs import services as lifecycle


class RouteBundle(models.Model):
    """The exact woven route/claim input whose connecting text was generated together."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    fingerprint = models.CharField(max_length=64, unique=True)
    snapshot = models.JSONField()
    # Its latest generation (part 9 spec, J5); a retry is a new job, its attempt counted.
    job = models.ForeignKey("jobs.Job", on_delete=models.PROTECT, related_name="bundles")
    # A reviewer wrote its texts by hand, whatever the model did (a refused model blocks no one).
    by_hand = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)

    @property
    def state(self) -> lifecycle.JobWord:
        """The word Studio shows (unchanged by part 9): ready once written by hand, else its
        generation's, a stuck one reading as failed."""
        return "ready" if self.by_hand else lifecycle.word(self.job)

    @property
    def code(self) -> str:
        return "" if self.by_hand else lifecycle.said(self.job)[0]


class TextState(models.TextChoices):
    PENDING = "pending"
    READY = "ready"
    REWRITING = "rewriting"
    APPROVED = "approved"


class TextOrigin(models.TextChoices):
    """Who wrote the current text: the model, or a person through an edit (#500)."""

    MODEL = "model"
    PERSON = "person"


class TextKind(models.TextChoices):
    """Where on a route a text stands: before it, at a stop, or between two."""

    INTRODUCTION = "introduction"
    WHY = "why"
    BRIDGE = "bridge"


class TextAction(models.TextChoices):
    """What one review event did: a logging move of the text's table (`tracks/_moves.py`)."""

    EDIT = "edit"
    APPROVE = "approve"
    SELF_APPROVE = "self-approve"
    REWRITE = "rewrite"
    REWRITTEN = "rewritten"


class ConnectingText(models.Model):
    State = TextState
    Origin = TextOrigin
    Kind = TextKind

    bundle = models.ForeignKey(
        RouteBundle, on_delete=models.CASCADE, related_name="connecting_texts"
    )
    key = models.CharField(max_length=240)
    kind = models.CharField(max_length=16, choices=TextKind.choices)
    context = models.JSONField()
    text = models.TextField(blank=True)
    state = models.CharField(max_length=16, choices=TextState.choices, default=TextState.PENDING)
    version = models.PositiveIntegerField(default=1)
    flags = models.JSONField(default=list)
    origin = models.CharField(max_length=16, choices=TextOrigin.choices, default=TextOrigin.MODEL)

    class Meta:
        ordering = ["pk"]
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["bundle", "key"], name="tracks_route_text_key")
        ]


class TextReviewEvent(models.Model):
    Action = TextAction

    text = models.ForeignKey(ConnectingText, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=16, choices=TextAction.choices)
    version = models.PositiveIntegerField()
    note = models.TextField(blank=True)
    body = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["pk"]


class NamedTrack(models.Model):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    target_key = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=120)
    bundle = models.ForeignKey(RouteBundle, on_delete=models.PROTECT, related_name="tracks")
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    published_at = models.DateTimeField(default=timezone.now)
