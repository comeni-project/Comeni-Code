"""A landing: a batch of approved drafts as one commit and one pull request (M4.6 spec, M4L.3)."""

import uuid
from typing import ClassVar

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from code_api import secrets
from code_api.config.landing import GitHubApp
from code_api.drafts.services import Draft


class LandingState(models.TextChoices):
    PENDING = "pending"
    REFUSED = "refused"
    OPEN = "open"
    FAILED = "failed"
    MERGED = "merged"
    CLOSED = "closed"


class Landing(models.Model):
    """One batch of approved drafts, landed as one commit and one pull request (M4.6, M4L.3)."""

    State = LandingState

    # A landing in one of these holds its drafts: a failed one can still merge on a re-run, so its
    # drafts wait until an operator closes it (plan ruling, Review Focus 1).
    LIVE: ClassVar = (State.PENDING, State.OPEN, State.FAILED, State.MERGED)

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    started_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    started_at = models.DateTimeField(default=timezone.now)
    state = models.CharField(max_length=16, choices=State.choices, default=State.PENDING)
    # Where its branch and pull request are: another repository, linked since, has other numbers.
    repository = models.TextField(blank=True)
    main_head = models.TextField(blank=True)  # the commit the landing was built on
    branch = models.TextField(blank=True)
    pull_number = models.PositiveIntegerField(null=True, blank=True)
    pull_url = models.TextField(blank=True)
    # GitHub's merge commit, once merged: a build containing it lands the drafts (M4F.3).
    merge_commit = models.TextField(blank=True)
    reason = models.TextField(blank=True)  # why it was refused or failed, in words
    # When a worker took it; a landing claimed long ago and still pending was interrupted (#203).
    claimed_at = models.DateTimeField(null=True, blank=True)
    # Whether GitHub turned auto-merge on; without it a failed landing never goes back to open.
    auto_merge = models.BooleanField(default=False)

    def __str__(self) -> str:
        return f"landing {self.public_id} ({self.state})"


class LandingDraft(models.Model):
    """One draft in a landing, at the revision it lands at. `live` while the landing holds it."""

    landing = models.ForeignKey(Landing, on_delete=models.CASCADE, related_name="batch_entries")
    draft = models.ForeignKey(Draft, on_delete=models.PROTECT, related_name="landings")
    revision = models.PositiveIntegerField()
    live = models.BooleanField(default=True)
    dropped_code = models.CharField(max_length=6, blank=True)
    dropped_reason = models.TextField(blank=True)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["draft"], condition=Q(live=True), name="landing_one_live_landing_per_draft"
            )
        ]

    def __str__(self) -> str:
        return f"{self.draft.node_id} r{self.revision} in {self.landing.public_id}"


class GitHubLink(models.Model):
    """The GitHub App an operator linked on the Settings page (settings 1, S5): one row, or none.
    Without an installation it is not used yet."""

    ONLY = 1

    id = models.PositiveSmallIntegerField(primary_key=True, default=ONLY)
    app_id = models.TextField()
    slug = models.TextField()
    page = models.TextField()  # the App's own page on GitHub
    key_sealed = models.BinaryField()
    fingerprint = models.TextField()  # as GitHub lists the App's keys
    repository = models.TextField()
    installation_id = models.TextField(blank=True, default="")
    # What the last check found, as `ProblemOut` (landing's schemas), and when.
    found = models.JSONField(default=list)
    checked_at = models.DateTimeField(default=timezone.now)
    linked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        constraints: ClassVar = [
            models.CheckConstraint(condition=Q(id=1), name="landing_one_github_link")
        ]

    def app(self) -> GitHubApp | None:
        """As the client takes it; None when its key cannot be opened any more."""
        key = secrets.open_(bytes(self.key_sealed))
        if key is None:
            return None
        return GitHubApp(
            app_id=self.app_id,
            installation_id=self.installation_id,
            private_key=key,
            repository=self.repository,
            api_url=settings.CODE_GITHUB_API_URL,
            checked=self.checked_at.isoformat(),
        )
