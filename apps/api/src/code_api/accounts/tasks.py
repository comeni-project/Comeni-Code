"""The accounts' periodic work (M8.1)."""

from celery import shared_task

from code_api.accounts.account import unverified


@shared_task(name="code_api.accounts.tasks.prune_unverified")
def prune_unverified() -> int:
    """Delete accounts left unverified for seven days, so an address someone claimed and never
    proved is free again (D1). Returns how many were deleted."""
    deleted = 0
    for user in unverified():
        user.delete()
        deleted += 1
    return deleted
