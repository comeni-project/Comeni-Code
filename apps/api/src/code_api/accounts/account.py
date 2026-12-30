"""A person's own account (M8.1): what is unverified, what they can export, how it is deleted."""

from datetime import timedelta
from typing import Any

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from celery import shared_task
from django.core.management import call_command
from django.db import transaction
from django.db.models import Exists, OuterRef, QuerySet
from django.utils import timezone

from code_api.accounts import invites
from code_api.accounts._personal import personal
from code_api.accounts.models import Invite, User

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


def methods(user: User) -> list[str]:
    """How the account signs in: a password, GitHub, or both."""
    found = ["password"] if user.has_usable_password() else []
    providers = SocialAccount.objects.filter(user=user).values_list("provider", flat=True)
    return found + sorted(set(providers))


def export(user: User) -> dict[str, Any]:
    """Everything Code keeps for this person, and nothing about anyone else (D4), with the
    evidence log under "evidence", in seq order (M8.2 D4)."""
    accepted = Invite.objects.filter(accepted_by=user).order_by("accepted_at")
    return {
        "format": 1,
        "account": {
            "public_id": str(user.public_id),
            "email": user.email,
            "name": user.name,
            "role": user.role,
            "created_at": user.date_joined.isoformat(),
            "methods": methods(user),
        },
        "age_confirmed_at": None
        if user.age_confirmed_at is None
        else user.age_confirmed_at.isoformat(),
        "invites": [
            {"role": invite.role, "accepted_at": invite.accepted_at.isoformat()}
            for invite in accepted
            if invite.accepted_at is not None
        ],
        **{held.key: held.export(user) for held in personal()},
    }


@transaction.atomic
def anonymise(user: User) -> None:
    """Delete what identifies the person and keep the row, so Studio's history (drafts,
    reviews, skeleton owners) still points at it as a former member (D4). Their other sessions
    end: the password hash changes and the account is inactive. The row is locked first, so what
    is on its way for the account waits, and then finds it gone (#652)."""
    User.objects.select_for_update(no_key=True).get(pk=user.pk)
    invites.withdraw_from(user)
    invites.forget(user)
    EmailAddress.objects.filter(user=user).delete()
    SocialAccount.objects.filter(user=user).delete()
    for held in personal():  # the learner's record goes with them (M8.2 D4)
        held.forget(user)
    user.email = f"deleted-{user.public_id}@invalid"
    user.name = ""
    user.role = ""
    user.is_active = False
    user.deleted_at = timezone.now()
    user.set_unusable_password()
    user.save()


@shared_task(name="code_api.accounts.account.prune_unverified")
def prune_unverified() -> int:
    """Delete accounts left unverified for seven days, so an address someone claimed and never
    proved is free again (D1). Returns how many were deleted."""
    deleted = 0
    for user in unverified():
        user.delete()
        deleted += 1
    return deleted


@shared_task(name="code_api.accounts.account.clear_sessions")
def clear_sessions() -> None:
    """Delete expired sessions: allauth writes the address used to sign in into each."""
    call_command("clearsessions")
