"""A person's own account (M8.1 D4): read, rename, export, delete. Never another person's."""

import time
from datetime import datetime
from typing import Any

from allauth.account import app_settings as allauth_account
from allauth.account.authentication import get_authentication_records
from django.contrib.auth import logout
from django.db import transaction
from django.http import HttpRequest, JsonResponse
from django.utils import timezone
from ninja import Router, Schema, Status
from pydantic import Field

from code_api.accounts import account, people
from code_api.accounts.access import hold, member, signed_in
from code_api.accounts.models import AccessEvent, User
from code_api.errors import DomainError, Message

router = Router(tags=["accounts"], auth=signed_in())


class SignInAgain(DomainError):
    code, status = "CA0113", 403
    says = "Sign in again to delete your account."


class LastLinkOut(Schema):
    at: datetime
    by: str

    @staticmethod
    def of(made: AccessEvent | None) -> LastLinkOut | None:
        return (
            None if made is None or made.by is None else LastLinkOut(at=made.at, by=made.by.called)
        )


class AccountOut(Schema):
    name: str
    email: str
    role: str
    created_at: datetime
    methods: list[str]
    last_link: LastLinkOut | None

    @staticmethod
    def of(user: User) -> AccountOut:
        return AccountOut(
            name=user.name,
            email=user.email,
            role=user.role,
            created_at=user.date_joined,
            methods=account.methods(user),
            last_link=LastLinkOut.of(account.last_link(user)),
        )


class RenameIn(Schema):
    name: str = Field(max_length=150)


def _signed_in_recently(request: HttpRequest) -> bool:
    """A real sign-in by any method (password, code, GitHub) within allauth's reauthentication
    timeout. allauth's own check waves through an account with no password; deleting is too
    final for that (final review)."""
    records = get_authentication_records(request)
    return bool(records) and (
        time.time() - records[-1]["at"] < allauth_account.REAUTHENTICATION_TIMEOUT
    )


@router.get("", response=AccountOut)
def read(request: HttpRequest) -> AccountOut:
    return AccountOut.of(member(request))


@router.patch("", response=AccountOut)
@transaction.atomic
def rename(request: HttpRequest, body: RenameIn) -> AccountOut:
    user = member(request)
    hold(user)
    user.name = body.name.strip()
    user.save(update_fields=["name"])
    return AccountOut.of(user)


@router.get("/export")
def export(request: HttpRequest) -> Any:
    answer = JsonResponse(account.export(member(request)), json_dumps_params={"indent": 2})
    name = f"comeni-code-{timezone.localdate():%Y-%m-%d}.json"
    answer["Content-Disposition"] = f'attachment; filename="{name}"'
    return answer


@router.post("/delete", response={204: None, 403: Message, 409: Message})
def delete(request: HttpRequest) -> Status[None]:
    """Anonymise the account after a recent sign-in; never the last active operator."""
    user = member(request)
    if not _signed_in_recently(request):
        raise SignInAgain()
    people.leave(user)
    logout(request)
    return Status(204, None)
