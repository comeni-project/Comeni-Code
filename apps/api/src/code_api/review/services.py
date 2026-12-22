"""A person's review of a submission: their answers, their verdicts, the decision (M4.5, M4.9a).
Other apps use only the names in `__all__`. A draft moves only through `drafts.services.moving`;
who may judge is `accounts.services.judging`."""

from collections.abc import Mapping, Sequence
from typing import ClassVar

from code_api.drafts.services import Draft, DraftPart
from code_api.review._keys import Key, Pictured, align, label, review_keys, same
from code_api.review._reading import Reading
from code_api.review._steps import (
    Answered,
    Asked,
    ChecklistFails,
    Contributor,
    Given,
    Keyed,
    NeedsNote,
    NeedsReason,
    NeedsScoreAgreement,
    NoSuchKey,
    NoSuchQuestion,
    NotAnswered,
    NotApproved,
    NothingToSendBack,
    NotSubmittedRevision,
    Queued,
    QueuedKey,
    Reviewed,
    SentBack,
    Sheet,
    WrongAnswerKind,
    answer,
    approve,
    asked,
    question_of,
    queue,
    review_of,
    send_back,
    sent_back,
    set_verdicts,
    submit,
    withdraw,
)
from code_api.review.models import Review, Verdict
from code_api.review.schemas import requests_out

__all__ = [
    "Answered",
    "Asked",
    "ChecklistFails",
    "Contributor",
    "Given",
    "Key",
    "Keyed",
    "NeedsNote",
    "NeedsReason",
    "NeedsScoreAgreement",
    "NoSuchKey",
    "NoSuchQuestion",
    "NotAnswered",
    "NotApproved",
    "NotSubmittedRevision",
    "NothingToSendBack",
    "Pictured",
    "Queued",
    "QueuedKey",
    "Reading",
    "Review",
    "Reviewed",
    "SentBack",
    "SentBackRequests",
    "Sheet",
    "Verdict",
    "WrongAnswerKind",
    "align",
    "answer",
    "approve",
    "asked",
    "label",
    "queue",
    "question_of",
    "review_keys",
    "review_of",
    "same",
    "send_back",
    "sent_back",
    "set_verdicts",
    "submit",
    "withdraw",
]


class SentBackRequests(DraftPart):
    """What review sent back, on a draft's page, while it has not been submitted again (M4V.4)."""

    field: ClassVar[str] = "requests"

    def fill(self, drafts: Sequence[Draft]) -> Mapping[int, object]:
        return {key: requests_out(back) for key, back in sent_back(drafts).items()}
