"""A draft's event written straight, as a test sets up a history (the app writes events only
through its moves, part 10 spec, A4)."""

from code_api.accounts.models import User
from code_api.drafts.services import Draft, DraftEvent


def record(
    draft: Draft,
    kind: str,
    *,
    by: User | None,
    revision: int | None = None,
    reason: str = "",
    self_approved: bool = False,
    answered: int | None = None,
    wrong: int | None = None,
    blocks: int | None = None,
) -> DraftEvent:
    return DraftEvent.objects.create(
        draft=draft,
        kind=kind,
        by=by,
        revision=revision,
        reason=reason,
        self_approved=self_approved,
        answered=answered,
        wrong=wrong,
        blocks=blocks,
    )


def fresh(*drafts: Draft) -> list[Draft]:
    """The drafts as the database holds them now, as a route reads them by id."""
    return [Draft.objects.get(pk=draft.pk) for draft in drafts]
