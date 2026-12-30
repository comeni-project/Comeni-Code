"""The accounts API (M4.3 spec, M4A.1–M4A.3): who is asking, invites, and the team.

Studio routes take `studio(min_role)`; looking up and accepting an invite takes no account,
since the invitee has none yet.
"""

from datetime import datetime
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.http import HttpRequest
from django.middleware.csrf import get_token
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.utils import check_csrf
from pydantic import field_validator

from code_api.accounts import invites, team
from code_api.accounts.access import member, studio
from code_api.accounts.adapter import AGE_KEY
from code_api.accounts.models import Invite, User
from code_api.accounts.roles import Role
from code_api.accounts.schemas import MemberOut
from code_api.authoring import authoring
from code_api.errors import DomainError, Message
from code_api.learning import services as evidence

router = Router(tags=["accounts"])


class NoCsrfToken(DomainError):
    """Accepting is a write with no account needed first, so a third-party page could otherwise
    make a visitor accept (#163)."""

    code, status = "CA0110", 403
    says = "Accepting an invite needs the page's CSRF token."


class AgeNeedsCsrf(DomainError):
    code, status = "CA0114", 403
    says = "Confirming your age needs the page's CSRF token."


class SignInToAccept(DomainError):
    code, status = "CA0111", 401
    says = "Sign in, or create an account, with the invite's address to accept it."


class MeOut(Schema):
    user: MemberOut | None
    # What the account's log holds (self-hosting part 2, A1); a browser with the same asks nothing.
    evidence: str | None = None
    # Whether lessons are written here; false on a site of published content (part 4, P9).
    authoring: bool


class InviteIn(Schema):
    email: str
    role: Role

    @field_validator("email")
    @classmethod
    def _an_address(cls, value: str) -> str:
        try:
            validate_email(value)
        except ValidationError as wrong:
            raise ValueError(f"{value!r} is not an email address") from wrong
        return value


class InviteOut(Schema):
    """What an invitee sees before signing up."""

    email: str
    role: str


class PendingInviteOut(Schema):
    public_id: UUID
    email: str
    role: str
    expires_at: datetime

    @staticmethod
    def of(invite: Invite) -> PendingInviteOut:
        return PendingInviteOut(
            public_id=invite.public_id,
            email=invite.email,
            role=invite.role,
            expires_at=invite.expires_at,
        )


@router.get("/me", response=MeOut)
def me(request: HttpRequest) -> MeOut:
    """Who is signed in, or null. Always 200: signed out is not an error (M4A.3).

    It also hands out the CSRF cookie: every page asks this first, so the first write in a fresh
    browser (a password reset opened from an email) carries a token (#234).
    """
    get_token(request)
    user = request.user
    if not isinstance(user, User):
        return MeOut(user=None, authoring=authoring())
    return MeOut(
        user=MemberOut.of(user), evidence=evidence.fingerprint(user), authoring=authoring()
    )


@router.get("/invites/{token}", response={200: InviteOut, 404: Message, 410: Message})
def look_up(request: HttpRequest, token: str) -> InviteOut:
    found = invites.usable(token)
    return InviteOut(email=found.email, role=found.role)


@router.post(
    "/invites/{token}/accept",
    response={200: MeOut, 401: Message, 403: Message, 404: Message, 409: Message, 410: Message},
)
def accept(request: HttpRequest, token: str) -> MeOut:
    """The signed-in account takes the invite's role (M8.1 D3), if it verified the invite's
    address and holds no role yet. It needs the CSRF token."""
    if check_csrf(request) is not None:
        raise NoCsrfToken()
    if not isinstance(request.user, User):
        raise SignInToAccept()
    found = invites.usable(token)
    with transaction.atomic():
        team.lock()
        return MeOut(user=MemberOut.of(invites.accept(found, request.user)), authoring=authoring())


@router.post("/account/age", response={204: None, 403: Message})
def confirm_age(request: HttpRequest) -> Status[None]:
    """Record in the session that the visitor confirmed 13 or older, before GitHub's redirect;
    a new GitHub account needs it (M8.1 D2). It changes the session, so it needs the CSRF token."""
    if check_csrf(request) is not None:
        raise AgeNeedsCsrf()
    request.session[AGE_KEY] = timezone.now().isoformat()
    return Status(204, None)


@router.post(
    "/team/invites",
    auth=studio(Role.OPERATOR),
    response={201: PendingInviteOut, 409: Message},
)
def invite(request: HttpRequest, body: InviteIn) -> Status[PendingInviteOut]:
    made, token = invites.mint(body.email, body.role, by=member(request))
    invites.send(made, token)
    return Status(201, PendingInviteOut.of(made))


@router.get("/team/invites", auth=studio(Role.OPERATOR), response=list[PendingInviteOut])
def pending_invites(request: HttpRequest) -> list[PendingInviteOut]:
    return [PendingInviteOut.of(invite) for invite in invites.pending_invites()]


@router.delete(
    "/team/invites/{public_id}",
    auth=studio(Role.OPERATOR),
    response={204: None, 404: Message},
)
def revoke(request: HttpRequest, public_id: UUID) -> Status[None]:
    found = invites.pending_invites().filter(public_id=public_id).first()
    if found is None:
        raise invites.NoSuchInvite("No pending invite has this id.")
    invites.revoke(found)
    return Status(204, None)


class TeamMemberOut(MemberOut):
    active: bool

    @staticmethod
    def of(user: User) -> TeamMemberOut:
        return TeamMemberOut(
            public_id=user.public_id,
            email=user.email,
            name=user.name,
            role=user.role,
            active=user.is_active,
        )


class RoleIn(Schema):
    role: Role


def _member_locked(public_id: UUID) -> User:
    """The member to change, read once the team is locked."""
    team.lock()
    found = User.objects.filter(public_id=public_id, deleted_at__isnull=True).first()
    if found is None:
        raise team.NoSuchMember()
    return found


@router.get("/team/members", auth=studio(Role.OPERATOR), response=list[TeamMemberOut])
def members(request: HttpRequest) -> list[TeamMemberOut]:
    return [TeamMemberOut.of(user) for user in User.objects.exclude(role="").order_by("email")]


@router.patch(
    "/team/members/{public_id}",
    auth=studio(Role.OPERATOR),
    response={200: TeamMemberOut, 404: Message, 409: Message},
)
def change_role(request: HttpRequest, public_id: UUID, body: RoleIn) -> TeamMemberOut:
    with transaction.atomic():
        found = _member_locked(public_id)
        if body.role != Role.OPERATOR:
            team.may_stop_operating(found)
            invites.withdraw_from(found)
        found.role = body.role
        found.save(update_fields=["role"])
    return TeamMemberOut.of(found)


@router.post(
    "/team/members/{public_id}/deactivate",
    auth=studio(Role.OPERATOR),
    response={200: TeamMemberOut, 404: Message, 409: Message},
)
def deactivate(request: HttpRequest, public_id: UUID) -> TeamMemberOut:
    """The account and its history stay; it can no longer sign in, and its session ends."""
    with transaction.atomic():
        found = _member_locked(public_id)
        team.may_stop_operating(found)
        invites.withdraw_from(found)
        found.is_active = False
        found.sessions_ended += 1
        found.save(update_fields=["is_active", "sessions_ended"])
    return TeamMemberOut.of(found)
