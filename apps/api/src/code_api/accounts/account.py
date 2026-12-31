"""A person's own account (M8.1): what is unverified, what they can export, how it is deleted."""

from datetime import timedelta
from typing import Any

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from celery import shared_task
from django.contrib.auth import SESSION_KEY
from django.contrib.sessions.models import Session
from django.core.management import call_command
from django.db import transaction
from django.db.models import Exists, OuterRef, QuerySet
from django.utils import timezone

from code_api.accounts._personal import personal
from code_api.accounts.models import AccessEvent, AccessKind, User
from code_api.accounts.schemas import MemberOut

UNVERIFIED_FOR = timedelta(days=7)


def unproven() -> QuerySet[User]:
    """Sign-ups that never proved their address (D1): a blank role, no verified address, no GitHub,
    not already deleted. They give way to whoever proves it, or whom an operator adds."""
    verified = EmailAddress.objects.filter(user=OuterRef("pk"), verified=True)
    return User.objects.filter(
        role="", deleted_at__isnull=True, socialaccount__isnull=True
    ).exclude(Exists(verified))


def unverified() -> QuerySet[User]:
    """Those left so for UNVERIFIED_FOR."""
    return unproven().filter(date_joined__lt=timezone.now() - UNVERIFIED_FOR)


def methods(user: User) -> list[str]:
    """How the account signs in: a password, GitHub, or both."""
    found = ["password"] if user.has_usable_password() else []
    providers = SocialAccount.objects.filter(user=user).values_list("provider", flat=True)
    return found + sorted(set(providers))


def last_link(user: User) -> AccessEvent | None:
    """The last password link an operator made for the account: it opens the account, so its owner
    sees who made one and when (A9)."""
    links = AccessEvent.objects.filter(account=user, by__isnull=False)
    made = links.filter(kind__in=AccessKind.links()).select_related("by")
    return made.order_by("-pk").first()


def export(user: User) -> dict[str, Any]:
    """Everything Code keeps for this person (D4), with the evidence log under "evidence", in seq
    order (M8.2 D4). Of anyone else it names only the operator who changed their access."""
    kept = AccessEvent.objects.filter(account=user).select_related("by").order_by("pk")
    return {
        "format": 1,
        "account": {
            **MemberOut.of(user).model_dump(mode="json"),
            "created_at": user.date_joined.isoformat(),
            "methods": methods(user),
        },
        "age_confirmed_at": None
        if user.age_confirmed_at is None
        else user.age_confirmed_at.isoformat(),
        "access": [
            {
                "kind": event.kind,
                "at": event.at.isoformat(),
                "from": event.role_from,
                "to": event.role_to,
                "by": event.by.called if event.by else None,
            }
            for event in kept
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
    EmailAddress.objects.filter(user=user).delete()
    SocialAccount.objects.filter(user=user).delete()
    # allauth writes the address into each session, and Django keeps no index of whose each is.
    for session in Session.objects.iterator():
        if session.get_decoded().get(SESSION_KEY) == str(user.pk):
            session.delete()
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
