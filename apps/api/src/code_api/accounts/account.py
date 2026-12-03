"""A person's own account (M8.1): what is unverified, what they can export, how it is deleted."""

from datetime import timedelta

from allauth.account.models import EmailAddress
from django.db.models import Exists, OuterRef, QuerySet
from django.utils import timezone

from code_api.accounts.models import User

UNVERIFIED_FOR = timedelta(days=7)


def unverified() -> QuerySet[User]:
    """Learner accounts that never proved their address within UNVERIFIED_FOR (D1): a blank role,
    no verified address, no GitHub, not already deleted."""
    verified = EmailAddress.objects.filter(user=OuterRef("pk"), verified=True)
    return User.objects.filter(
        role="",
        deleted_at__isnull=True,
        socialaccount__isnull=True,
        date_joined__lt=timezone.now() - UNVERIFIED_FOR,
    ).exclude(Exists(verified))
