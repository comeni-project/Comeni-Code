"""The accounts an operator runs (self-hosting part 5, A1, A2, A7 to A9).

The one writer of who has a role and who may sign in. Every act takes one lock, asks again whether
its operator still is one, keeps a row saying who did it, and ends the links it makes stale.
"""

import logging
from datetime import timedelta
from enum import StrEnum
from typing import Any
from uuid import UUID

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, connection, transaction
from django.db.models import Count, Exists, F, OuterRef, Q, QuerySet
from django.utils import timezone

from code_api.accounts._github import offered_providers
from code_api.accounts.access import active
from code_api.accounts.account import anonymise, unproven
from code_api.accounts.links import link_for
from code_api.accounts.models import AccessEvent, AccessKind, User
from code_api.accounts.roles import Role
from code_api.config.limits import LINK_DAYS
from code_api.errors import DomainError
from code_api.site import sends_mail

log = logging.getLogger(__name__)

_TEAM_LOCK = 0x7EA4  # one advisory lock for every change to who has access
PAGE = 50


class AlreadyThere(DomainError):
    """The address has an account; what to do about it differs with how it stands."""

    code = "CA0107"

    def __init__(self, held: User) -> None:
        super().__init__(
            f"{held.email} has an account. Change its role, or make it a new password link."
            if held.is_active
            else f"{held.email} has a deactivated account. Reactivate it, or remove it first."
        )


class LastOperator(DomainError):
    code = "CA0108"
    says = (
        "The site needs an operator who can sign in; make someone else one, and wait until they "
        "have set a password."
    )


class NoSuchPerson(DomainError):
    code, status = "CA0109", 404
    says = "No account has this id."


class NotVerified(DomainError):
    code = "CA0119"
    says = "This address was never verified. Add the person yourself, or remove this account."


class Stopped(DomainError):
    code = "CA0120"
    says = "This account is deactivated. Reactivate it first."


class NotYourself(DomainError):
    code = "CA0121"
    says = "You cannot stop your own account here. Delete it from your Account page."


class PersonState(StrEnum):
    ACTIVE = "active"
    NO_PASSWORD = "no-password"  # nor any linked sign-in
    NOT_VERIFIED = "not-verified"  # a sign-up that never proved its address
    DEACTIVATED = "deactivated"


# ── Reading ──────────────────────────────────────────────────────────────────────────────────────


def _people() -> QuerySet[User]:
    """Every account but the removed, with what `state` reads. A linked sign-in counts only where
    this site still offers it."""
    offered = SocialAccount.objects.filter(provider__in=offered_providers())
    linked = offered.filter(user=OuterRef("pk"))
    return User.objects.filter(deleted_at__isnull=True).annotate(
        linked=Exists(linked), unproven=Exists(unproven().filter(pk=OuterRef("pk")))
    )


def state(person: User) -> PersonState:
    """How an account `_people` read stands."""
    held: Any = person
    if not person.is_active:
        return PersonState.DEACTIVATED
    if held.unproven:
        return PersonState.NOT_VERIFIED
    return (
        PersonState.ACTIVE
        if held.linked or person.has_usable_password()
        else PersonState.NO_PASSWORD
    )


def listed(*, learners: bool, find: str, page: int) -> tuple[list[User], bool, dict[str, int]]:
    """One page of the team or the learners, whether there is more, and how many each holds."""
    found = _people().filter(Q(name__icontains=find) | Q(email__icontains=find))
    counts = found.aggregate(
        team=Count("pk", filter=~Q(role="")), learners=Count("pk", filter=Q(role=""))
    )
    of = found.filter(role="") if learners else found.exclude(role="")
    start = (page - 1) * PAGE
    rows = list(of.order_by("email")[start : start + PAGE + 1])
    return rows[:PAGE], len(rows) > PAGE, counts


def changes(*, account: UUID | None, before: int | None) -> tuple[list[AccessEvent], bool]:
    """What was changed, newest first: one account's, or everyone's."""
    kept = AccessEvent.objects.select_related("account", "by").order_by("-pk")
    if account is not None:
        kept = kept.filter(account__public_id=account)
    if before is not None:
        kept = kept.filter(pk__lt=before)
    rows = list(kept[: PAGE + 1])
    return rows[:PAGE], len(rows) > PAGE


# ── Changing ─────────────────────────────────────────────────────────────────────────────────────


def _lock() -> None:
    """One change at a time, in this transaction. Two operators demoting each other at once would
    otherwise each lock one row and wait on the other's (#163)."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_TEAM_LOCK])


def _operator(by: User) -> User:
    """Whoever is acting, as they are now that the lock is held."""
    _lock()
    return active(by, Role.OPERATOR, "run accounts")


def _found(public_id: UUID) -> User:
    person = _people().filter(public_id=public_id).first()
    if person is None:
        raise NoSuchPerson()
    return person


def _proven(public_id: UUID) -> User:
    person = _found(public_id)
    if state(person) is PersonState.NOT_VERIFIED:
        raise NotVerified()
    return person


def _keep(person: User, kind: AccessKind, by: User | None, *, was: str = "", now: str = "") -> None:
    AccessEvent.objects.create(account=person, kind=kind, by=by, role_from=was, role_to=now)


def _operates(person: User) -> bool:
    return person.role == Role.OPERATOR and person.is_active


def _change(person: User, **fields: Any) -> None:
    """Write the fields, and end the links the change makes stale: the account's own and, when an
    operator stops being one, those they made that could still work."""
    operated = _operates(person)
    for name, value in fields.items():
        setattr(person, name, value)
    person.link_count += 1
    person.save(update_fields=[*fields, "link_count"])
    if operated and not _operates(person):
        _end_links_of(person)


def _end_links_of(operator: User) -> None:
    lately = timezone.now() - timedelta(seconds=settings.PASSWORD_RESET_TIMEOUT)
    made = AccessEvent.objects.filter(by=operator, kind__in=AccessKind.links(), at__gte=lately)
    User.objects.filter(pk__in=made.values("account")).update(link_count=F("link_count") + 1)


def _stop(person: User) -> None:
    """Refused when nobody else could run the site. Read while the lock is held, so two operators
    stepping down at once cannot both succeed. One who never set a password is no help: their
    link may end with whoever made it."""
    if not _operates(person):
        return
    others = _people().filter(role=Role.OPERATOR).exclude(pk=person.pk)
    if not any(state(other) is PersonState.ACTIVE for other in others):
        raise LastOperator()


@transaction.atomic
def add(email: str, *, name: str = "", role: str = "", by: User) -> tuple[User, str]:
    """An account for someone the operator knows, and the link that sets its password. The address
    counts as verified on the operator's word; a sign-up that only claimed it gives way."""
    by = _operator(by)
    email = email.strip()
    unproven().filter(email__iexact=email).delete()
    held = User.objects.filter(email__iexact=email).first()
    if held is not None:
        raise AlreadyThere(held)
    try:
        with transaction.atomic():
            made = User.objects.create_user(email, name=name.strip(), role=role)
            EmailAddress.objects.create(user=made, email=made.email, verified=True, primary=True)
    except IntegrityError:  # someone signed up with it this moment
        raise AlreadyThere(User.objects.get(email__iexact=email)) from None
    _keep(made, AccessKind.ADDED, by, now=role)
    return _found(made.public_id), link_for(made)


@transaction.atomic
def link(public_id: UUID, *, by: User) -> tuple[User, str]:
    """A new password link; the one before it stops working."""
    by = _operator(by)
    person = _proven(public_id)
    if not person.is_active:
        raise Stopped()
    _change(person)
    _keep(person, AccessKind.LINK, by)
    return person, link_for(person)


@transaction.atomic
def change_role(public_id: UUID, role: str, *, by: User) -> User:
    by = _operator(by)
    person = _proven(public_id)
    was = person.role
    if role != was:
        if role != Role.OPERATOR:
            _stop(person)
        _change(person, role=role)
        _keep(person, AccessKind.ROLE, by, was=was, now=role)
    return person


@transaction.atomic
def deactivate(public_id: UUID, *, by: User) -> User:
    """Sign-in stops and every session ends; the account, its work and its address stay."""
    by = _operator(by)
    person = _proven(public_id)
    if person.pk == by.pk:
        raise NotYourself()
    if person.is_active:
        _stop(person)
        _change(person, is_active=False, sessions_ended=person.sessions_ended + 1)
        _keep(person, AccessKind.DEACTIVATED, by)
    return person


@transaction.atomic
def deactivate_from_the_server(account: User) -> User:
    """By whoever runs the server, before a restored site opens (self-hosting part 8, B9): the only
    operator on its older list may be the one who has left. Someone else must be able to run it."""
    _lock()
    person = _found(account.public_id)
    if person.is_active:
        _stop(person)
        _change(person, is_active=False, sessions_ended=person.sessions_ended + 1)
        _keep(person, AccessKind.DEACTIVATED, None)
    return person


@transaction.atomic
def reactivate(public_id: UUID, *, by: User) -> User:
    by = _operator(by)
    person = _found(public_id)
    if not person.is_active:
        _change(person, is_active=True)
        _keep(person, AccessKind.REACTIVATED, by)
    return person


@transaction.atomic
def remove(public_id: UUID, *, by: User) -> None:
    """What a person's own *Delete my account* does: the address is free again."""
    by = _operator(by)
    person = _found(public_id)
    if person.pk == by.pk:
        raise NotYourself()
    _remove(person, by)


@transaction.atomic
def leave(person: User) -> None:
    """A person deletes their own account."""
    _lock()
    now = _found(person.public_id)
    _remove(now, now)


def _remove(person: User, by: User) -> None:
    _stop(person)
    was, operated = person.role, _operates(person)
    anonymise(person)
    if operated:
        _end_links_of(person)
    _keep(person, AccessKind.REMOVED, by, was=was)


# ── Telling them ─────────────────────────────────────────────────────────────────────────────────


def tell(person: User, link: str, *, added: bool) -> bool | None:
    """Mail the link, once the change is saved. False when the mail did not go, None on a site that
    sends none: the operator has the link either way."""
    if not sends_mail():
        return None
    site = settings.CODE_WEB_ORIGIN
    first = (
        f"You have been given an account on Comeni Code at {site}, under this address."
        if added
        else f"Whoever runs Comeni Code at {site} made you a link to set a new password."
    )
    try:
        send_mail(
            subject="Your Comeni Code account" if added else "Set a new Comeni Code password",
            message=(
                f"{first}\n\nSet your password here, within {LINK_DAYS} days:\n\n{link}\n\n"
                "The link works once. If it stops working, ask them for another.\n"
            ),
            from_email=None,
            recipient_list=[person.email],
        )
    except (OSError, ValueError) as error:  # the relay, or a setting no mail can be made with
        log.warning("a password link was not mailed: %s", type(error).__name__)
        return False
    return True
