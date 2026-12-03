"""allauth's signals that accounts listen to (M8.1)."""

from typing import Any

from allauth.account.models import EmailAddress
from allauth.account.signals import password_reset
from django.dispatch import receiver


@receiver(password_reset)
def _a_reset_proves_the_address(sender: Any, request: Any, user: Any, **kwargs: Any) -> None:
    """A reset was mailed to the account's one address and opened there, so the address is the
    owner's: it becomes verified. This is how an owner takes back an account someone else
    signed up with their address and never verified (M8.1 D1)."""
    EmailAddress.objects.filter(user=user, email__iexact=user.email).update(verified=True)
