"""Accounts left unverified for seven days are deleted (M8.1 D1)."""

from datetime import timedelta
from typing import Any

import pytest
from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.utils import timezone

from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.accounts.services import prune_unverified
from code_api.celery import beat

pytestmark = pytest.mark.django_db


def account(email: str, *, days: int, verified: bool = False, role: str = "") -> User:
    user = User.objects.create_user(email, role=role)
    User.objects.filter(pk=user.pk).update(date_joined=timezone.now() - timedelta(days=days))
    EmailAddress.objects.create(user=user, email=email, verified=verified, primary=True)
    return user


def test_accounts_unverified_for_seven_days_are_deleted() -> None:
    stale = account("stale@example.org", days=8)
    kept = [
        account("fresh@example.org", days=6),
        account("verified@example.org", days=8, verified=True),
        account("staff@example.org", days=8, role=Role.AUTHOR),
    ]
    github = account("github@example.org", days=8)
    SocialAccount.objects.create(user=github, provider="github", uid="7")
    assert prune_unverified() == 1
    assert not User.objects.filter(pk=stale.pk).exists()
    assert User.objects.filter(pk__in=[user.pk for user in [*kept, github]]).count() == 4


def test_pruning_is_scheduled_daily(settings: Any) -> None:
    entry = beat()["accounts-prune-unverified"]
    assert entry["task"] == "code_api.accounts.account.prune_unverified"
    assert entry["schedule"] == 24 * 60 * 60
