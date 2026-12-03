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

from code_api.accounts import account
from code_api.accounts.access import signed_in
from code_api.accounts.api import _leaves_an_operator, _team_change
from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.content.schemas import Message

router = Router(tags=["accounts"], auth=signed_in())


class AccountOut(Schema):
    name: str
    email: str
    role: str
    created_at: datetime
    methods: list[str]

    @staticmethod
    def of(user: User) -> AccountOut:
        return AccountOut(
            name=user.name,
            email=user.email,
            role=user.role,
            created_at=user.date_joined,
            methods=account.methods(user),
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


def _user(request: HttpRequest) -> User:
    user = request.user
    assert isinstance(user, User)
    return user


@router.get("", response=AccountOut)
def read(request: HttpRequest) -> AccountOut:
    return AccountOut.of(_user(request))


@router.patch("", response=AccountOut)
def rename(request: HttpRequest, body: RenameIn) -> AccountOut:
    user = _user(request)
    user.name = body.name.strip()
    user.save(update_fields=["name"])
    return AccountOut.of(user)


@router.get("/export")
def export(request: HttpRequest) -> Any:
    answer = JsonResponse(account.export(_user(request)), json_dumps_params={"indent": 2})
    name = f"comeni-code-{timezone.localdate():%Y-%m-%d}.json"
    answer["Content-Disposition"] = f'attachment; filename="{name}"'
    return answer


@router.post("/delete", response={204: None, 403: Message, 409: Message})
def delete(request: HttpRequest) -> Status[None] | Status[Message]:
    """Anonymise the account after a recent sign-in; never the last active operator."""
    user = _user(request)
    if not _signed_in_recently(request):
        detail = "Sign in again to delete your account."
        return Status(403, Message(detail=detail, code="CA0113"))
    with transaction.atomic():
        _team_change()
        if user.role == Role.OPERATOR and user.is_active and not _leaves_an_operator(user):
            detail = "Make someone else an operator first; Studio needs one."
            return Status(409, Message(detail=detail, code="CA0108"))
        account.anonymise(user)
    logout(request)
    return Status(204, None)
