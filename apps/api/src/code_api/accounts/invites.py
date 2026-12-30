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
from django.db.models import Q, QuerySet
from django.utils import timezone

from code_api.accounts.models import Invite, User
from code_api.accounts.roles import Role
from code_api.errors import DomainError

LIFETIME = timedelta(days=7)


class State(StrEnum):
    PENDING = "pending"
    EXPIRED = "expired"
    REVOKED = "revoked"
    USED = "used"


class AlreadyAMember(DomainError):
    """The address's account already holds a Studio role."""

    code = "CA0107"

    def __init__(self, email: str) -> None:
        super().__init__(
            f"{email} is already on the team; an operator changes its role on the Team page."
        )


class NoSuchInvite(DomainError):
    code, status = "CA0103", 404
    says = "No invite has this link."


class Expired(DomainError):
    code, status = "CA0104", 410
    says = "This invite has expired; ask for a new one."


class Withdrawn(DomainError):
    code, status = "CA0105", 410
    says = "This invite was withdrawn; ask for a new one."


class Used(DomainError):
    code, status = "CA0106", 410
    says = "This invite has been used already."


class WrongAddress(DomainError):
    """The signed-in account has not verified the invite's address."""

    code, status = "CA0112", 403

    def __init__(self, email: str) -> None:
        super().__init__(f"This invite is for {email}: sign in with that address to accept it.")


_SPENT: dict[State, type[DomainError]] = {
    State.EXPIRED: Expired,
    State.REVOKED: Withdrawn,
    State.USED: Used,
}


def require_pending(invite: Invite) -> None:
    if (spent := _SPENT.get(state(invite))) is not None:
        raise spent()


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


def usable(token: str) -> Invite:
    """The pending invite for `token`, or why there is none."""
    invite = Invite.objects.filter(token_hash=_hash(token)).first()
    if invite is None:
        raise NoSuchInvite()
    require_pending(invite)
    return invite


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


@transaction.atomic
def accept(invite: Invite, user: User) -> User:
    """The signed-in account takes the invite's role, and the invite is spent (M8.1 D3).

    The account must have verified the invite's address, compared case-insensitively, and hold
    no role yet; a role is changed on the Team page. The invite and the user are re-read under
    row locks, so two accepts racing on one link cannot both spend it.
    """
    locked = Invite.objects.select_for_update().get(pk=invite.pk)
    member = User.objects.select_for_update().get(pk=user.pk)
    require_pending(locked)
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


def withdraw_from(operator: User) -> None:
    """Withdraw what an operator who stops operating had sent, so none of it outlives their say:
    an invite made for themselves would let them back in."""
    pending_invites().filter(invited_by=operator).update(revoked_at=timezone.now())


def forget(user: User) -> None:
    """Take a deleted person's address off every invite, and withdraw those still waiting."""
    theirs = Invite.objects.filter(Q(accepted_by=user) | Q(email__iexact=user.email))
    pending_invites().filter(pk__in=theirs.values("pk")).update(revoked_at=timezone.now())
    theirs.update(email=f"deleted-{user.public_id}@invalid")


def revoke(invite: Invite) -> None:
    invite.revoked_at = timezone.now()
    invite.save(update_fields=["revoked_at"])
