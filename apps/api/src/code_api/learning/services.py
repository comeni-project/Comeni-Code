"""A learner's evidence: stored, never derived (M8.2). Other apps use only the names in `__all__`;
no Studio app reads it (invariant 9)."""

from typing import ClassVar

from code_api.accounts.services import Personal, User
from code_api.learning.evidence import (
    EvidenceRefusedOut,
    Refused,
    TooManyBatches,
    after,
    as_entry,
    highest,
    read,
    store,
)

__all__ = [
    "Evidence",
    "EvidenceRefusedOut",
    "Refused",
    "TooManyBatches",
    "after",
    "as_entry",
    "highest",
    "read",
    "store",
]


class Evidence(Personal):
    """A learner's record, in their export and gone when they are forgotten (M8.2 D4)."""

    key: ClassVar[str] = "evidence"

    def export(self, user: User) -> list[dict[str, object]]:
        return [as_entry(row) for row in user.evidence.order_by("seq")]

    def forget(self, user: User) -> None:
        user.evidence.all().delete()
