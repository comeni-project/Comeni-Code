"""A person reads, renames, exports and deletes their own account (M8.1 D4)."""

import json
from typing import Any

import pytest
from allauth.account.models import EmailAddress
from django.test import Client

from code_api.accounts import invites
from code_api.accounts.models import Invite, User
from code_api.accounts.roles import Role
from code_api.jobs import lifecycle
from code_api.requests.services import SkeletonImport

pytestmark = pytest.mark.django_db

AUTH = "/_allauth/browser/v1/auth"
PASSWORD = "correct horse battery staple"


def member(email: str = "ada@example.org", role: str = "") -> User:
    user = User.objects.create_user(email, password=PASSWORD, role=role)
    EmailAddress.objects.create(user=user, email=email, verified=True, primary=True)
    return user


def signed_in(client: Client, email: str = "ada@example.org") -> Any:
    """A real password sign-in, so allauth records it as recent."""
    body = json.dumps({"email": email, "password": PASSWORD})
    answer = client.post(f"{AUTH}/login", body, content_type="application/json")
    assert answer.status_code == 200, answer.content
    return answer


def test_an_account_reads_and_renames_itself(client: Client) -> None:
    member()
    signed_in(client)
    read = client.get("/api/account").json()
    assert (read["email"], read["role"], read["methods"]) == ("ada@example.org", "", ["password"])
    renamed = client.patch("/api/account", {"name": "Ada L."}, content_type="application/json")
    assert renamed.json()["name"] == "Ada L." and User.objects.get().name == "Ada L."


def test_the_account_needs_a_signed_in_person(client: Client) -> None:
    assert client.get("/api/account").status_code == 401


def test_the_export_holds_only_this_account(client: Client) -> None:
    ada = member()
    member("grace@example.org")
    Invite.objects.create(
        email=ada.email,
        role=Role.AUTHOR,
        token_hash="x" * 64,
        accepted_by=ada,
        accepted_at=ada.date_joined,
        expires_at=ada.date_joined,
    )
    signed_in(client)
    answer = client.get("/api/account/export")
    assert answer["Content-Disposition"].startswith('attachment; filename="comeni-code-')
    data = answer.json()
    assert data["format"] == 1 and data["account"]["email"] == "ada@example.org"
    assert [invite["role"] for invite in data["invites"]] == ["author"]
    assert "grace@example.org" not in answer.content.decode()


def test_delete_needs_a_recent_sign_in_ca0113(client: Client) -> None:
    client.force_login(member())
    answer = client.post("/api/account/delete")
    assert (answer.status_code, answer.json()["code"]) == (403, "CA0113")
    assert User.objects.get().is_active


def test_delete_anonymises_and_studio_history_keeps_its_rows(client: Client) -> None:
    member("other-op@example.org", role=Role.OPERATOR)
    ada = member(role=Role.OPERATOR)
    made = SkeletonImport.objects.create(
        job=lifecycle.start("skeleton", by=ada),
        owner=ada,
        source_kind="openstax",
        source_url="https://openstax.org/x",
        source_version="1",
        licence="CC BY 4.0",
        outline="1. Cells",
    )
    signed_in(client)
    assert client.post("/api/account/delete").status_code == 204
    gone = User.objects.get(pk=ada.pk)
    assert gone.email == f"deleted-{gone.public_id}@invalid"
    assert (gone.name, gone.role, gone.is_active) == ("", "", False)
    assert gone.deleted_at is not None and not gone.has_usable_password()
    assert not EmailAddress.objects.filter(user=gone).exists()
    assert SkeletonImport.objects.get(pk=made.pk).owner_id == gone.pk
    assert client.get("/api/me").json() == {"user": None, "evidence": None, "authoring": True}


def test_the_last_active_operator_cannot_delete_409_ca0108(client: Client) -> None:
    member(role=Role.OPERATOR)
    signed_in(client)
    answer = client.post("/api/account/delete")
    assert (answer.status_code, answer.json()["code"]) == (409, "CA0108")
    assert User.objects.get().is_active


def test_a_deleted_address_can_sign_up_again(client: Client) -> None:
    ada = member()
    signed_in(client)
    client.post("/api/account/delete")
    body = json.dumps({"email": "ada@example.org", "password": PASSWORD, "thirteen_or_older": True})
    answer = Client().post(f"{AUTH}/signup", body, content_type="application/json")
    assert answer.status_code == 401  # signed up, waiting for the mailed code
    assert User.objects.get(email="ada@example.org").pk != ada.pk


def test_a_tab_open_when_the_account_is_deleted_is_signed_out(client: Client) -> None:
    member()
    other = Client()
    signed_in(other)
    signed_in(client)
    client.post("/api/account/delete")
    assert other.get("/api/me").json() == {"user": None, "evidence": None, "authoring": True}


def test_studio_lists_no_learners(client: Client) -> None:
    member()
    operator = member("op@example.org", role=Role.OPERATOR)
    client.force_login(operator)
    emails = [row["email"] for row in client.get("/api/team/members").json()]
    assert emails == ["op@example.org"]


def test_a_github_only_account_also_needs_a_recent_sign_in(client: Client) -> None:
    # Final review: allauth counts an account without a password as recently signed in; Code
    # asks for a real sign-in record either way.
    user = User.objects.create_user("gh@example.org")
    client.force_login(user)
    answer = client.post("/api/account/delete")
    assert (answer.status_code, answer.json()["code"]) == (403, "CA0113")


def test_deleting_leaves_the_address_on_no_invite(client: Client) -> None:
    """Accepted, or still waiting and written another way: neither names a deleted person."""
    ada = member()
    accepted, _ = invites.mint("ada@example.org", Role.AUTHOR, by=None)
    accepted.accepted_at, accepted.accepted_by = ada.date_joined, ada
    accepted.save()
    waiting, _ = invites.mint("Ada@Example.org", Role.AUTHOR, by=None)
    other, _ = invites.mint("grace@example.org", Role.AUTHOR, by=None)
    signed_in(client)
    assert client.post("/api/account/delete").status_code == 204
    assert not Invite.objects.filter(email__iexact="ada@example.org").exists()
    waiting.refresh_from_db()
    other.refresh_from_db()
    assert invites.state(waiting) is invites.State.REVOKED
    assert (other.email, invites.state(other)) == ("grace@example.org", invites.State.PENDING)


def test_an_operator_who_deletes_their_account_leaves_no_usable_invite(client: Client) -> None:
    member("other-op@example.org", role=Role.OPERATOR)
    ada = member(role=Role.OPERATOR)
    made, _ = invites.mint("back@example.org", Role.OPERATOR, by=ada)
    signed_in(client)
    assert client.post("/api/account/delete").status_code == 204
    made.refresh_from_db()
    assert invites.state(made) is invites.State.REVOKED


def test_expired_sessions_are_cleared_every_day() -> None:
    """allauth writes the address into a session, so an expired one is not left behind."""
    from datetime import timedelta
    from importlib import import_module

    from django.contrib.sessions.models import Session
    from django.utils import timezone

    from code_api.celery import beat

    Session.objects.create(session_key="old", session_data="x", expire_date=timezone.now())
    later = timezone.now() + timedelta(days=1)
    Session.objects.create(session_key="live", session_data="x", expire_date=later)
    entry = beat()["accounts-clear-sessions"]
    assert entry["schedule"] == 24 * 60 * 60
    module, name = str(entry["task"]).rsplit(".", 1)
    getattr(import_module(module), name)()
    assert [row.session_key for row in Session.objects.all()] == ["live"]
