"""Studio's models not yet in their own apps (part 10 moves each)."""

import uuid
from typing import ClassVar

from django.conf import settings
from django.db import models
from django.utils import timezone

from code_api.drafts.services import Draft, DraftEvent
from code_api.jobs import lifecycle

# How Studio words a request's grouping, unchanged by part 9.
GROUPING_WORDS = {
    "queued": "pending",
    "running": "running",
    "succeeded": "ready",
    "refused": "unavailable",
    "failed": "unavailable",
    "stuck": "unavailable",
    "cancelled": "unavailable",
}


class ContentRequest(models.Model):
    """A proposed topic, independent of the index; people decide whether it proceeds."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    title = models.CharField(max_length=240)
    # `titles.key` of the title; unique among requests not declined (decisions spec D3).
    grouping_key = models.CharField(max_length=64, null=True)
    # The latest declined request with the same key, when this one was opened after it (#505).
    earlier = models.ForeignKey("self", null=True, on_delete=models.SET_NULL, related_name="later")
    proposal = models.JSONField(default=dict)
    region = models.TextField(blank=True)
    request_type = models.CharField(max_length=16, default="goal")
    suggestions = models.JSONField(default=list)
    # Its latest look for duplicates (part 9 spec, J5); none for a request never grouped.
    grouping_job = models.ForeignKey(
        "jobs.Job", null=True, on_delete=models.PROTECT, related_name="groupings"
    )
    description = models.TextField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    state = models.CharField(max_length=16, default="requested")
    version = models.PositiveIntegerField(default=1)
    merged_node_id = models.TextField(blank=True)
    merged_request = models.ForeignKey(
        "self", null=True, on_delete=models.PROTECT, related_name="merged_sources"
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="assigned_requests",
    )
    draft = models.ForeignKey(
        Draft, null=True, on_delete=models.PROTECT, related_name="content_requests"
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        on_delete=models.SET_NULL,
        related_name="review_requests",
    )
    snoozed_until = models.DateTimeField(null=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["created_at", "pk"]
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["grouping_key"],
                condition=~models.Q(state="declined"),
                name="studio_request_live_title",
            )
        ]

    @property
    def grouping_state(self) -> str:
        """The word Studio shows (unchanged by part 9): pending, running, ready, or unavailable
        when it could not be grouped (refused, failed, stuck) or never was."""
        if self.grouping_job is None:
            return "unavailable"
        return GROUPING_WORDS[lifecycle.state_now(self.grouping_job)]


class RequestSubmission(models.Model):
    """An opaque learner receipt; retries with the same caller ID add no demand."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    idempotency_key = models.UUIDField(unique=True)
    request = models.ForeignKey(
        ContentRequest, on_delete=models.CASCADE, related_name="submissions"
    )
    title = models.CharField(max_length=240)
    description = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)
    route_goals = models.JSONField(default=list)


class RequestDecision(models.Model):
    """The actor and reason for one request transition, committed with its state."""

    request = models.ForeignKey(ContentRequest, on_delete=models.CASCADE, related_name="decisions")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=16)
    before = models.CharField(max_length=16)
    after = models.CharField(max_length=16)
    version = models.PositiveIntegerField()
    reason = models.TextField(blank=True)
    node_id = models.TextField(blank=True)
    target_request = models.UUIDField(null=True)
    snoozed_until = models.DateTimeField(null=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["version"]
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["request", "version"], name="studio_request_decision_once"
            )
        ]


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
    def state(self) -> str:
        """The word Studio shows (unchanged by part 9): ready once written by hand, else its
        generation's, a stuck one reading as failed."""
        return "ready" if self.by_hand else lifecycle.word(self.job)

    @property
    def code(self) -> str:
        return "" if self.by_hand else lifecycle.said(self.job)[0]


class ConnectingText(models.Model):
    bundle = models.ForeignKey(RouteBundle, on_delete=models.CASCADE, related_name="texts")
    key = models.CharField(max_length=240)
    kind = models.CharField(max_length=16)
    context = models.JSONField()
    text = models.TextField(blank=True)
    state = models.CharField(max_length=16, default="pending")
    version = models.PositiveIntegerField(default=1)
    flags = models.JSONField(default=list)
    # Who wrote the current text: the model, or a person through an edit (#500).
    origin = models.CharField(max_length=16, default="model")

    class Meta:
        ordering = ["pk"]
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["bundle", "key"], name="studio_route_text_key")
        ]


class TextReviewEvent(models.Model):
    text = models.ForeignKey(ConnectingText, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=16)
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


class SkeletonImport(models.Model):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    source_kind = models.CharField(max_length=32)
    source_url = models.TextField()
    source_version = models.CharField(max_length=240)
    licence = models.CharField(max_length=240)
    outline = models.TextField()
    # Its drafting and judging (part 9 spec, J5): its state and code are the job's.
    job = models.ForeignKey("jobs.Job", on_delete=models.PROTECT, related_name="skeletons")
    version = models.PositiveIntegerField(default=1)
    candidates = models.JSONField(default=dict)
    result = models.JSONField(default=dict)
    scores = models.JSONField(default=list)
    calls = models.JSONField(default=list)
    mappings = models.JSONField(default=dict)
    sent = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now)

    @property
    def state(self) -> str:
        """The word Studio shows (unchanged by part 9); a stuck run reads as failed."""
        return lifecycle.word(self.job)

    @property
    def code(self) -> str:
        return lifecycle.said(self.job)[0]


class Review(models.Model):
    """One reviewer's answers to the questions of one submission (M4.5 spec, M4R.4). Keyed on the
    submission, its `submitted` event, not the revision: a revision submitted again after a
    rejection or a send back is a new submission, and its review starts empty (#188)."""

    draft = models.ForeignKey(Draft, on_delete=models.CASCADE, related_name="reviews")
    submission = models.ForeignKey(DraftEvent, on_delete=models.CASCADE, related_name="reviews")
    # The event that closed it, an approval or a send back (part 10 spec, A2).
    decision = models.OneToOneField(
        DraftEvent, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    number = models.PositiveIntegerField()  # the revision reviewed
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    answers = models.JSONField(default=dict)  # question id → what was given
    started_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["submission", "reviewer"], name="studio_one_review_per_reviewer"
            )
        ]

    def __str__(self) -> str:
        return f"review of {self.draft.node_id} r{self.number}"


class Verdict(models.Model):
    """One reviewer's verdict on one key of one submission (M4.9a spec, M4V.3): approved, or
    changes with a note. Cleared by deleting the row."""

    class Given(models.TextChoices):
        APPROVED = "approved"
        CHANGES = "changes"

    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="verdicts")
    key = models.CharField(max_length=200)
    kind = models.CharField(max_length=16)  # the key's kind (M4V.1), kept for M5's analysis
    verdict = models.CharField(max_length=16, choices=Given.choices)
    note = models.TextField(blank=True)
    score_agreement = models.BooleanField(null=True, blank=True)
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["review", "key"], name="studio_one_verdict_per_key")
        ]

    def __str__(self) -> str:
        return f"{self.verdict} {self.key}"
