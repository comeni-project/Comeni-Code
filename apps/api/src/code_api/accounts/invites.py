"""Invites: minted, looked up, accepted and revoked (M4.3 spec, M4A.2).

A token exists only in the invite's link; the table holds its SHA-256. Since M8.1 an invite grants
its role to a signed-in account that verified its address; it no longer creates one (D3).
"""

import hashlib
import secrets
from datetime import timedelta
from enum import StrEnum

from allauth.account.models import EmailAddress
from django.conf import settings
from django.core.mail import send_mail
from django.db import connection, transaction
from django.db.models import QuerySet
from django.utils import timezone

from code_api.accounts.models import Invite, User
from code_api.accounts.roles import Role

LIFETIME = timedelta(days=7)


class State(StrEnum):
    PENDING = "pending"
    EXPIRED = "expired"
    REVOKED = "revoked"
    USED = "used"


class AlreadyAMember(Exception):
    """The address's account already holds a Studio role: change it on the Team page."""


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def state(invite: Invite) -> State:
    if invite.accepted_at is not None:
        return State.USED
    if invite.revoked_at is not None:
        return State.REVOKED
    if invite.expires_at <= timezone.now():
        return State.EXPIRED
    return State.PENDING


def find(token: str) -> Invite | None:
    return Invite.objects.filter(token_hash=_hash(token)).first()


def link(token: str) -> str:
    return f"{settings.CODE_WEB_ORIGIN}/join/{token}"


def pending_invites() -> QuerySet[Invite]:
    """Every invite still usable, oldest first: the database's filter for `State.PENDING`."""
    return Invite.objects.filter(
        accepted_at__isnull=True, revoked_at__isnull=True, expires_at__gt=timezone.now()
    ).order_by("created_at")


@transaction.atomic
def mint(email: str, role: Role, *, by: User | None) -> tuple[Invite, str]:
    """A new invite and its token; any pending one to the same address is revoked.

    Minting for one address is serialised by a lock on it, so two at once cannot both stay
    pending (#161).
    """
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext(lower(%s)))", [email])
    # An account may exist (a learner): the invite grants it a role. One holding a role is
    # changed on the Team page instead (M8.1 D3).
    if User.objects.filter(email__iexact=email).exclude(role="").exists():
        raise AlreadyAMember(email)
    now = timezone.now()
    pending_invites().filter(email__iexact=email).update(revoked_at=now)
    token = secrets.token_urlsafe(32)
    invite = Invite.objects.create(
        email=email,
        role=role,
        token_hash=_hash(token),
        invited_by=by,
        created_at=now,
        expires_at=now + LIFETIME,
    )
    return invite, token


def send(invite: Invite, token: str) -> None:
    days = LIFETIME.days
    send_mail(
        subject="You're invited to Comeni Code Studio",
        message=(
            f"You're invited to join Comeni Code's Studio as {invite.role}.\n\n"
            f"Open this link within {days} days, sign in or create an account with this "
            f"address, then accept:\n\n{link(token)}\n\nThe link works once.\n"
        ),
        from_email=None,
        recipient_list=[invite.email],
    )


class NotPending(Exception):
    """The invite was spent, withdrawn or expired."""


class WrongAddress(Exception):
    """The signed-in account has not verified the invite's address."""


@transaction.atomic
def accept(invite: Invite, user: User) -> User:
    """The signed-in account takes the invite's role, and the invite is spent (M8.1 D3).

    The account must have verified the invite's address, compared case-insensitively, and hold
    no role yet; a role is changed on the Team page. The invite and the user are re-read under
    row locks, so two accepts racing on one link cannot both spend it.
    """
    locked = Invite.objects.select_for_update().get(pk=invite.pk)
    member = User.objects.select_for_update().get(pk=user.pk)
    if state(locked) is not State.PENDING:
        raise NotPending(locked.public_id)
    if member.role:
        raise AlreadyAMember(member.email)
    if not EmailAddress.objects.filter(
        user=member, email__iexact=locked.email, verified=True
    ).exists():
        raise WrongAddress(locked.email)
    member.role = locked.role
    member.save(update_fields=["role"])
    locked.accepted_at = timezone.now()
    locked.accepted_by = member
    locked.save(update_fields=["accepted_at", "accepted_by"])
    return member


def revoke(invite: Invite) -> None:
    invite.revoked_at = timezone.now()
    invite.save(update_fields=["revoked_at"])
