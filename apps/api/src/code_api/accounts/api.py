"""The accounts API (M4.3 spec, M4A.1–M4A.3): who is asking, invites, and the team.

Studio routes take `studio(min_role)`; looking up and accepting an invite takes no account,
since the invitee has none yet.
"""

from datetime import datetime
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import connection, transaction
from django.http import HttpRequest
from django.middleware.csrf import get_token
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.utils import check_csrf
from pydantic import field_validator

from code_api.accounts import invites
from code_api.accounts.access import studio
from code_api.accounts.adapter import AGE_KEY
from code_api.accounts.models import Invite, User
from code_api.accounts.roles import Role
from code_api.content.schemas import Message
from code_api.learning import evidence

router = Router(tags=["accounts"])

_SPENT = {
    invites.State.EXPIRED: ("This invite has expired; ask for a new one.", "CA0104"),
    invites.State.REVOKED: ("This invite was withdrawn; ask for a new one.", "CA0105"),
    invites.State.USED: ("This invite has been used already.", "CA0106"),
}


class MemberOut(Schema):
    """A member, named by public id; the integer key never leaves the database (M4A.1)."""

    public_id: UUID
    email: str
    name: str
    role: str

    @staticmethod
    def of(user: User) -> MemberOut:
        return MemberOut(public_id=user.public_id, email=user.email, name=user.name, role=user.role)


class MeOut(Schema):
    user: MemberOut | None
    # The account's highest evidence seq: the browser fetches when it is ahead (M8.2 D5).
    evidence_seq: int | None = None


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
        return MeOut(user=None)
    return MeOut(user=MemberOut.of(user), evidence_seq=evidence.highest(user))


def _usable(token: str) -> Invite | Status[Message]:
    """The pending invite for `token`, or why there is none: 404 unknown, 410 spent."""
    invite = invites.find(token)
    if invite is None:
        return Status(404, Message(detail="No invite has this link.", code="CA0103"))
    current = invites.state(invite)
    if current is not invites.State.PENDING:
        detail, code = _SPENT[current]
        return Status(410, Message(detail=detail, code=code))
    return invite


@router.get("/invites/{token}", response={200: InviteOut, 404: Message, 410: Message})
def look_up(request: HttpRequest, token: str) -> Status[InviteOut] | Status[Message]:
    found = _usable(token)
    if isinstance(found, Status):
        return found
    return Status(200, InviteOut(email=found.email, role=found.role))


@router.post(
    "/invites/{token}/accept",
    response={200: MeOut, 401: Message, 403: Message, 404: Message, 409: Message, 410: Message},
)
def accept(request: HttpRequest, token: str) -> Status[MeOut] | Status[Message]:
    """The signed-in account takes the invite's role (M8.1 D3), if it verified the invite's
    address and holds no role yet. It needs the CSRF token, so a third-party page cannot make a
    visitor accept (#163)."""
    if check_csrf(request) is not None:
        detail = "Accepting an invite needs the page's CSRF token."
        return Status(403, Message(detail=detail, code="CA0110"))
    user = request.user
    if not isinstance(user, User):
        detail = "Sign in, or create an account, with the invite's address to accept it."
        return Status(401, Message(detail=detail, code="CA0111"))
    found = _usable(token)
    if isinstance(found, Status):
        return found
    try:
        with transaction.atomic():
            _team_change()
            member = invites.accept(found, user)
    except invites.NotPending:
        detail, code = _SPENT[invites.state(Invite.objects.get(pk=found.pk))]
        return Status(410, Message(detail=detail, code=code))
    except invites.WrongAddress:
        detail = f"This invite is for {found.email}: sign in with that address to accept it."
        return Status(403, Message(detail=detail, code="CA0112"))
    except invites.AlreadyAMember:
        detail = "You're already on the team; an operator changes your role on the Team page."
        return Status(409, Message(detail=detail, code="CA0107"))
    return Status(200, MeOut(user=MemberOut.of(member)))


@router.post("/account/age", response={204: None, 403: Message})
def confirm_age(request: HttpRequest) -> Status[None] | Status[Message]:
    """Record in the session that the visitor confirmed 13 or older, before GitHub's redirect;
    a new GitHub account needs it (M8.1 D2). It changes the session, so it needs the CSRF token."""
    if check_csrf(request) is not None:
        detail = "Confirming your age needs the page's CSRF token."
        return Status(403, Message(detail=detail, code="CA0114"))
    request.session[AGE_KEY] = timezone.now().isoformat()
    return Status(204, None)


@router.post(
    "/team/invites",
    auth=studio(Role.OPERATOR),
    response={201: PendingInviteOut, 409: Message},
)
def invite(request: HttpRequest, body: InviteIn) -> Status[PendingInviteOut] | Status[Message]:
    by = request.user if isinstance(request.user, User) else None
    try:
        made, token = invites.mint(body.email, body.role, by=by)
    except invites.AlreadyAMember:
        detail = f"{body.email} is already a member; change their role instead."
        return Status(409, Message(detail=detail, code="CA0107"))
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
def revoke(request: HttpRequest, public_id: UUID) -> Status[None] | Status[Message]:
    found = Invite.objects.filter(public_id=public_id).first()
    if found is None or invites.state(found) is not invites.State.PENDING:
        return Status(404, Message(detail="No pending invite has this id.", code="CA0103"))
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


_LAST_OPERATOR = Message(
    detail="Studio needs an active operator; make someone else an operator first.", code="CA0108"
)
_NO_MEMBER = Message(detail="No member has this id.", code="CA0109")


_TEAM_LOCK = 0x7EA4  # one advisory lock for every change to the team


def _team_change() -> None:
    """Serialise team changes in this transaction. Two operators demoting each other at once would
    otherwise each lock one row and wait on the other's: a deadlock, answered 500 (#163)."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_TEAM_LOCK])


def _leaves_an_operator(member: User) -> bool:
    """Whether another active operator remains if `member` stops being one. Read while the team
    lock is held, so two operators stepping down at once cannot both succeed."""
    others = User.objects.filter(role=Role.OPERATOR, is_active=True).exclude(pk=member.pk)
    return others.exists()


@router.get("/team/members", auth=studio(Role.OPERATOR), response=list[TeamMemberOut])
def team(request: HttpRequest) -> list[TeamMemberOut]:
    members = User.objects.exclude(role="").order_by("email")
    return [TeamMemberOut.of(member) for member in members]


@router.patch(
    "/team/members/{public_id}",
    auth=studio(Role.OPERATOR),
    response={200: TeamMemberOut, 404: Message, 409: Message},
)
def change_role(
    request: HttpRequest, public_id: UUID, body: RoleIn
) -> Status[TeamMemberOut] | Status[Message]:
    with transaction.atomic():
        _team_change()
        member = User.objects.filter(public_id=public_id).first()
        if member is None:
            return Status(404, _NO_MEMBER)
        demoted = member.role == Role.OPERATOR and body.role != Role.OPERATOR
        if demoted and member.is_active and not _leaves_an_operator(member):
            return Status(409, _LAST_OPERATOR)
        member.role = body.role
        member.save(update_fields=["role"])
    return Status(200, TeamMemberOut.of(member))


@router.post(
    "/team/members/{public_id}/deactivate",
    auth=studio(Role.OPERATOR),
    response={200: TeamMemberOut, 404: Message, 409: Message},
)
def deactivate(request: HttpRequest, public_id: UUID) -> Status[TeamMemberOut] | Status[Message]:
    """The account and its history stay; it can no longer sign in, and its session ends."""
    with transaction.atomic():
        _team_change()
        member = User.objects.filter(public_id=public_id).first()
        if member is None:
            return Status(404, _NO_MEMBER)
        if member.role == Role.OPERATOR and member.is_active and not _leaves_an_operator(member):
            return Status(409, _LAST_OPERATOR)
        member.is_active = False
        member.save(update_fields=["is_active"])
    return Status(200, TeamMemberOut.of(member))
