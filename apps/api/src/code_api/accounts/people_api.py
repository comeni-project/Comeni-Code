"""The People page's routes (self-hosting part 5, A7 to A9): for operators. They show an account's
name, address, role and state, and never what its person learned or when they last signed in."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import HttpRequest
from ninja import Router, Schema, Status
from pydantic import Field, field_validator

from code_api.accounts import people
from code_api.accounts.access import member, studio
from code_api.accounts.models import AccessEvent, AccessKind, User
from code_api.accounts.roles import Role
from code_api.accounts.schemas import MemberOut
from code_api.errors import Message

router = Router(tags=["people"], auth=studio(Role.OPERATOR))

LEARNER: Literal[""] = ""


class PersonOut(MemberOut):
    state: people.PersonState

    @staticmethod
    def of(person: User) -> PersonOut:
        return PersonOut(**MemberOut.of(person).model_dump(), state=people.state(person))


class PeopleOut(Schema):
    people: list[PersonOut]
    more: bool
    # How many of those found are on the team, and how many are learners.
    team: int
    learners: int


class PersonIn(Schema):
    email: str = Field(max_length=254)
    name: str = Field("", max_length=150)
    role: Role | Literal[""] = LEARNER

    @field_validator("email")
    @classmethod
    def _an_address(cls, value: str) -> str:
        value = value.strip()
        try:
            validate_email(value)
        except ValidationError as wrong:
            raise ValueError(f"{value!r} is not an email address") from wrong
        return value


class RoleIn(Schema):
    role: Role | Literal[""]


class PasswordLinkOut(Schema):
    """The password link, shown this once. `mailed` is null on a site that sends no mail."""

    person: PersonOut
    link: str
    mailed: bool | None


class AccessChangeOut(Schema):
    id: int
    at: datetime
    kind: AccessKind
    who: str
    role_from: str
    role_to: str
    by: str | None  # null: from the command line

    @staticmethod
    def of(event: AccessEvent) -> AccessChangeOut:
        return AccessChangeOut(
            id=event.pk,
            at=event.at,
            kind=AccessKind(event.kind),
            who=event.account.called,
            role_from=event.role_from,
            role_to=event.role_to,
            by=event.by.called if event.by else None,
        )


class AccessChangesOut(Schema):
    changes: list[AccessChangeOut]
    more: bool


@router.get("", response=PeopleOut)
def listed(
    request: HttpRequest,
    role: Literal["team", "learner"] = "team",
    q: str = "",
    page: Annotated[int, Field(ge=1, le=100_000)] = 1,
) -> PeopleOut:
    rows, more, counts = people.listed(learners=role == "learner", find=q.strip(), page=page)
    return PeopleOut(people=[PersonOut.of(row) for row in rows], more=more, **counts)


@router.get("/changes", response=AccessChangesOut)
def changes(
    request: HttpRequest, account: UUID | None = None, before: int | None = None
) -> AccessChangesOut:
    rows, more = people.changes(account=account, before=before)
    return AccessChangesOut(changes=[AccessChangeOut.of(row) for row in rows], more=more)


@router.post("", response={201: PasswordLinkOut, 409: Message})
def add(request: HttpRequest, body: PersonIn) -> Status[PasswordLinkOut]:
    made, link = people.add(body.email, name=body.name, role=body.role, by=member(request))
    mailed = people.tell(made, link, added=True)
    return Status(201, PasswordLinkOut(person=PersonOut.of(made), link=link, mailed=mailed))


@router.post("/{public_id}/link", response={200: PasswordLinkOut, 404: Message, 409: Message})
def new_link(request: HttpRequest, public_id: UUID) -> PasswordLinkOut:
    person, link = people.link(public_id, by=member(request))
    mailed = people.tell(person, link, added=False)
    return PasswordLinkOut(person=PersonOut.of(person), link=link, mailed=mailed)


@router.post("/{public_id}/role", response={200: PersonOut, 404: Message, 409: Message})
def change_role(request: HttpRequest, public_id: UUID, body: RoleIn) -> PersonOut:
    return PersonOut.of(people.change_role(public_id, body.role, by=member(request)))


@router.post("/{public_id}/deactivate", response={200: PersonOut, 404: Message, 409: Message})
def deactivate(request: HttpRequest, public_id: UUID) -> PersonOut:
    return PersonOut.of(people.deactivate(public_id, by=member(request)))


@router.post("/{public_id}/reactivate", response={200: PersonOut, 404: Message, 409: Message})
def reactivate(request: HttpRequest, public_id: UUID) -> PersonOut:
    return PersonOut.of(people.reactivate(public_id, by=member(request)))


@router.post("/{public_id}/remove", response={204: None, 404: Message, 409: Message})
def remove(request: HttpRequest, public_id: UUID) -> Status[None]:
    people.remove(public_id, by=member(request))
    return Status(204, None)
