"""Model help with a draft: proposals, their scores, and the assistant's sessions (M5)."""

import uuid
from typing import ClassVar, Literal, cast

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from code_api.drafts.services import Draft, Revision
from code_api.jobs import services as lifecycle

# A proposal as Studio says it: its run's word (`jobs.WORDS`), or what a person did with it.
ProposalState = Literal["queued", "running", "ready", "refused", "failed", "accepted", "discarded"]


class ProposalOutcome(models.TextChoices):
    """What a person did with a proposal (`_accepting` writes it)."""

    ACCEPTED = "accepted"
    DISCARDED = "discarded"


class DraftProposal(models.Model):
    """Private drafting evidence; applying an answer is a separate, revision-bound action."""

    Outcome = ProposalOutcome

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    request_id = models.UUIDField(default=uuid.uuid4)
    draft = models.ForeignKey(Draft, on_delete=models.CASCADE, related_name="proposals")
    base_revision = models.ForeignKey(Revision, on_delete=models.PROTECT, related_name="proposals")
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    applied_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    kind = models.CharField(max_length=16, default="block")
    target = models.TextField(blank=True)
    instruction = models.TextField(blank=True)
    sources = models.JSONField(default=list)
    candidates = models.JSONField(default=list)
    context = models.JSONField(default=dict)
    prompt_id = models.TextField(blank=True)
    # Its run (part 9 spec, J5): queued, running, how it ended, why, and its deadline.
    job = models.ForeignKey("jobs.Job", on_delete=models.PROTECT, related_name="proposals")
    # What a person did with it; empty while it is only a run's answer.
    outcome = models.CharField(max_length=16, choices=ProposalOutcome.choices, blank=True)
    # The call whose answer is the candidate: its receipt names that call's model and settings.
    call = models.ForeignKey(
        "ai.AICall", null=True, on_delete=models.PROTECT, related_name="proposals"
    )
    raw = models.JSONField(null=True)
    candidate = models.JSONField(null=True)
    conflicts = models.JSONField(default=list)
    findings = models.JSONField(default=list)
    copy_digest = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    accepted_revision = models.ForeignKey(
        Revision, null=True, on_delete=models.PROTECT, related_name="accepted_proposals"
    )
    evaluations = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["draft", "request_id"], name="assist_proposal_request_once"
            )
        ]

    def clean(self) -> None:
        for revision in (self.base_revision, self.accepted_revision):
            if revision is not None and revision.draft_id != self.draft_id:
                raise ValidationError("A proposal's revisions belong to its own draft.")

    @property
    def state(self) -> ProposalState:
        """The word Studio shows (unchanged by part 9): what a person did with it, else its run's
        state, a stuck run reading as failed."""
        return cast(ProposalState, self.outcome) if self.outcome else lifecycle.word(self.job)

    @property
    def code(self) -> str:
        return lifecycle.said(self.job)[0]

    @property
    def detail(self) -> str:
        return lifecycle.said(self.job)[1]


class DraftScore(models.Model):
    """A final private judge score attached to the accepted revision and exact target value."""

    proposal = models.OneToOneField(DraftProposal, on_delete=models.PROTECT, related_name="+")
    draft = models.ForeignKey(Draft, on_delete=models.CASCADE, related_name="+")
    revision = models.ForeignKey(Revision, on_delete=models.PROTECT, related_name="+")
    call = models.ForeignKey("ai.AICall", on_delete=models.PROTECT, related_name="+")
    target = models.TextField()
    content_digest = models.CharField(max_length=64)
    rubric_version = models.TextField()
    overall = models.PositiveSmallIntegerField()
    parts = models.JSONField(default=dict)
    judge_model = models.TextField()
    judge_settings = models.JSONField(default=dict)


class AssistantSession(models.Model):
    """A private author conversation about one draft; transcripts do not enter AICall."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    draft = models.ForeignKey(Draft, on_delete=models.CASCADE, related_name="assistant_sessions")
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="assistant_sessions"
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-updated_at", "-pk"]


class AssistantTurn(models.Model):
    """One idempotent author turn and its answer, kept only in the owner's session."""

    session = models.ForeignKey(AssistantSession, on_delete=models.CASCADE, related_name="turns")
    number = models.PositiveSmallIntegerField()
    request_id = models.UUIDField()
    user_text = models.TextField()
    answer = models.TextField(blank=True)
    # Its one call, answered inside the author's request (part 9 spec, J5).
    job = models.ForeignKey("jobs.Job", on_delete=models.PROTECT, related_name="turns")
    created_at = models.DateTimeField(default=timezone.now)

    @property
    def state(self) -> lifecycle.JobWord:
        """The word Studio shows (unchanged by part 9); a turn whose request died reads failed."""
        return lifecycle.word(self.job)

    @property
    def code(self) -> str:
        return lifecycle.said(self.job)[0]

    class Meta:
        ordering = ["number"]
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["session", "number"], name="assist_assistant_turn"),
            models.UniqueConstraint(
                fields=["session", "request_id"], name="assist_assistant_request_once"
            ),
        ]


class AssistantAction(models.Model):
    """A bounded block replacement suggestion, optionally linked to its normal proposal."""

    turn = models.ForeignKey(AssistantTurn, on_delete=models.CASCADE, related_name="actions")
    number = models.PositiveSmallIntegerField()
    request_id = models.UUIDField(default=uuid.uuid4, unique=True)
    target = models.TextField()
    instruction = models.TextField()
    proposal = models.ForeignKey(
        DraftProposal,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assistant_actions",
    )
    code = models.TextField(blank=True)
    detail = models.TextField(blank=True)

    class Meta:
        ordering = ["number"]
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["turn", "number"], name="assist_assistant_action")
        ]
