"""A person's review of a submission: their answers, their verdict per block (M4.5, M4.9a)."""

from typing import ClassVar

from django.conf import settings
from django.db import models
from django.utils import timezone

from code_api.drafts.services import Draft, DraftEvent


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
                fields=["submission", "reviewer"], name="review_one_review_per_reviewer"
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
            models.UniqueConstraint(fields=["review", "key"], name="review_one_verdict_per_key")
        ]

    def __str__(self) -> str:
        return f"{self.verdict} {self.key}"
