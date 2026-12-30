"""A draft: a node's working copy, snapshotted per save (M4.4 spec, M4W.0, M4W.1), and its log.

A draft names its node by id, never a foreign key into the index (R1, M1P5.3), so rebuilding the
index never touches a draft. Its state is its latest revision; a revision is never changed.
"""

import json
import uuid
from typing import ClassVar

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from code_schema.files import PROVENANCE_FILE
from code_schema.provenance import Provenance


class DraftState(models.TextChoices):
    """A draft's state; each label is the one word Studio says it in (states spec, S4)."""

    OPEN = "open", "Open"
    SUBMITTED = "submitted", "In review"
    APPROVED = "approved", "Approved"
    LANDED = "landed", "Landed"  # final: its landing merged and the index holds it (M4F.3)
    DISCARDED = "discarded", "Discarded"


# A draft in one of these is its node's draft (M4.5 spec, M4R.3).
LIVE_STATES = (DraftState.OPEN, DraftState.SUBMITTED, DraftState.APPROVED)


class Draft(models.Model):
    """One node's working copy. At most one is live per node, which Postgres holds."""

    State = DraftState

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    node_id = models.TextField()
    # Where its folder was then. `folder_of` says where it is: the index may have moved it since.
    opened_in = models.TextField()
    state = models.CharField(max_length=16, choices=State.choices, default=State.OPEN)
    # The digest its node's files had when it was opened, its base version; empty for a new node
    # (self-hosting part 3, I6).
    base_digest = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["node_id"],
                condition=Q(state__in=[state.value for state in LIVE_STATES]),
                name="drafts_one_live_draft_per_node",
            )
        ]

    def __str__(self) -> str:
        return f"draft of {self.node_id} ({self.state})"


class Asset(models.Model):
    """One image file a draft holds, kept once however many revisions name it (M6IM.3)."""

    sha256 = models.CharField(max_length=64, primary_key=True)
    media_type = models.CharField(max_length=32)
    size = models.PositiveIntegerField()
    data = models.BinaryField()


class Revision(models.Model):
    """One save: the node's files exactly as they would land, and who saved them."""

    draft = models.ForeignKey(Draft, on_delete=models.CASCADE, related_name="revisions")
    number = models.PositiveIntegerField()
    texts = models.JSONField()  # its text files, by path: `NodeFiles.texts`
    # Each image file in the node's images/ by name, as its Asset's sha256 (M6.3 spec, M6IM.3).
    images = models.JSONField(default=dict, blank=True)
    saved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    saved_at = models.DateTimeField(default=timezone.now)
    change = models.TextField()
    origins = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["draft", "number"], name="drafts_revision_number")
        ]

    def __str__(self) -> str:
        return f"{self.draft.node_id} r{self.number}"

    @property
    def provenance(self) -> Provenance | None:
        """What its provenance.json holds; it parsed when it was saved."""
        text = self.texts.get(PROVENANCE_FILE)
        return None if text is None else Provenance.of(json.loads(text))


class DraftEvent(models.Model):
    """One transition, append-only, written with the state it made (M4.5 spec, M4R.5)."""

    class Kind(models.TextChoices):
        OPENED = "opened"
        SUBMITTED = "submitted"
        WITHDRAWN = "withdrawn"
        APPROVED = "approved"
        SENT_BACK = "sent_back"
        DISCARDED = "discarded"
        LANDING = "landing"
        LANDED = "landed"

    draft = models.ForeignKey(Draft, on_delete=models.CASCADE, related_name="events")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+"
    )
    at = models.DateTimeField(default=timezone.now)
    revision = models.PositiveIntegerField(null=True)  # the revision it concerned
    reason = models.TextField(blank=True)
    self_approved = models.BooleanField(default=False)
    # An approval's counts: how many questions answered, how many wrong (its review is
    # `Review.decision`'s, part 10 spec, A2).
    answered = models.PositiveIntegerField(null=True)
    wrong = models.PositiveIntegerField(null=True)
    blocks = models.PositiveIntegerField(null=True)  # an approval's keys, all approved (M4V.2)

    def __str__(self) -> str:
        return f"{self.kind} {self.draft.node_id}"
