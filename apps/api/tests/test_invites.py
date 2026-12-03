"""Invites, and sign-up only through one (spec M4A.2). Needs Compose's Postgres."""

import hashlib
import json
import re
from datetime import timedelta

import pytest
from django.core import mail
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from code_api.accounts.models import Invite, User
from code_api.accounts.roles import Role

pytestmark = pytest.mark.django_db

AUTH = "/_allauth/browser/v1/auth"
SIGNUP = f"{AUTH}/signup"
PASSWORD = "correct horse battery staple"


def operator(client: Client) -> User:
    user = User.objects.create_user("op@example.org", role=Role.OPERATOR)
    client.force_login(user)
    return user


def invite(client: Client, email: str = "ada@example.org", role: str = "author") -> str:
    """An operator invites; the token, read from the mail as the invitee would."""
    response = client.post(
        "/api/team/invites", {"email": email, "role": role}, content_type="application/json"
    )
    assert response.status_code == 201, response.content
    (token,) = re.findall(r"/join/([A-Za-z0-9_-]+)", str(mail.outbox[-1].body))
    return str(token)


def sign_up(client: Client, email: str, password: str = PASSWORD) -> int:
    body = json.dumps({"email": email, "password": password, "thirteen_or_older": True})
    return client.post(SIGNUP, body, content_type="application/json").status_code


def test_an_invite_is_mailed_with_its_link(client: Client) -> None:
    operator(client)
    token = invite(client)
    (message,) = mail.outbox
    assert message.to == ["ada@example.org"]
    assert f"http://127.0.0.1:5173/join/{token}" in message.body
    assert "author" in message.body


def test_the_token_is_stored_only_as_its_hash(client: Client) -> None:
    operator(client)
    token = invite(client)
    stored = Invite.objects.get()
    assert stored.token_hash == hashlib.sha256(token.encode()).hexdigest()
    assert token not in {getattr(stored, field.name) for field in Invite._meta.fields}


def test_a_token_looks_up_its_invite(client: Client) -> None:
    operator(client)
    token = invite(client, role="reviewer")
    client.logout()
    assert client.get(f"/api/invites/{token}").json() == {
        "email": "ada@example.org",
        "role": "reviewer",
    }


def test_an_unknown_token_is_404(client: Client) -> None:
    response = client.get("/api/invites/nothing-like-a-token")
    assert (response.status_code, response.json()["code"]) == (404, "CA0103")


@pytest.mark.parametrize(
    ("spoil", "code"),
    [
        ({"expires_at": timezone.now() - timedelta(seconds=1)}, "CA0104"),
        ({"revoked_at": timezone.now()}, "CA0105"),
        ({"accepted_at": timezone.now()}, "CA0106"),
    ],
)
def test_a_spent_invite_is_410(client: Client, spoil: dict[str, object], code: str) -> None:
    operator(client)
    token = invite(client)
    Invite.objects.update(**spoil)
    response = client.get(f"/api/invites/{token}")
    assert (response.status_code, response.json()["code"]) == (410, code)
    assert client.post(f"/api/invites/{token}/accept").status_code == 410


def test_a_new_invite_revokes_the_pending_one(client: Client) -> None:
    operator(client)
    first = invite(client)
    invite(client, role="reviewer")
    assert client.get(f"/api/invites/{first}").json()["code"] == "CA0105"


def test_inviting_a_member_is_409(client: Client) -> None:
    operator(client)
    response = client.post(
        "/api/team/invites",
        {"email": "OP@example.org", "role": "author"},
        content_type="application/json",
    )
    assert (response.status_code, response.json()["code"]) == (409, "CA0107")


@pytest.mark.parametrize("role", [Role.AUTHOR, Role.REVIEWER])
def test_only_an_operator_invites(client: Client, role: Role) -> None:
    client.force_login(User.objects.create_user("m@example.org", role=role))
    response = client.post(
        "/api/team/invites",
        {"email": "x@example.org", "role": "author"},
        content_type="application/json",
    )
    assert response.status_code == 403


def test_operators_list_and_revoke_pending_invites(client: Client) -> None:
    operator(client)
    token = invite(client, role="reviewer")
    (pending,) = client.get("/api/team/invites").json()
    assert (pending["email"], pending["role"]) == ("ada@example.org", "reviewer")
    assert client.delete(f"/api/team/invites/{pending['public_id']}").status_code == 204
    assert client.get("/api/team/invites").json() == []
    assert client.get(f"/api/invites/{token}").json()["code"] == "CA0105"


def test_invite_operator_prints_a_working_link(capsys: pytest.CaptureFixture[str]) -> None:
    call_command("invite_operator", "first@example.org")
    (token,) = re.findall(r"/join/([A-Za-z0-9_-]+)", capsys.readouterr().out)
    assert Client().get(f"/api/invites/{token}").json() == {
        "email": "first@example.org",
        "role": "operator",
    }


# #161: what the checkpoint review found.


def learner(client: Client, email: str = "ada@example.org") -> User:
    """A visitor signs up and enters the mailed code (M8.1 D1): a signed-in learner."""
    assert sign_up(client, email) == 401
    (code,) = re.findall(r"^(\d{6})$", str(mail.outbox[-1].body), re.MULTILINE)
    verify = json.dumps({"key": code})
    answer = client.post(f"{AUTH}/email/verify", verify, content_type="application/json")
    assert answer.status_code == 200, answer.content
    return User.objects.get(email__iexact=email)


def signed_up(client: Client, email: str = "ada@example.org") -> User:
    """A learner who accepted an author's invite to their address (M8.1 D3)."""
    operator(client)
    token = invite(client, email=email)
    client.logout()
    user = learner(client, email)
    assert client.post(f"/api/invites/{token}/accept").status_code == 200
    user.refresh_from_db()
    return user


def test_the_invites_address_is_verified_and_the_only_one(client: Client) -> None:
    from allauth.account.models import EmailAddress

    user = signed_up(client)
    (address,) = EmailAddress.objects.filter(user=user)
    assert (address.email, address.verified, address.primary) == ("ada@example.org", True, True)


def test_a_member_cannot_add_an_address(client: Client) -> None:
    from allauth.account.models import EmailAddress

    user = signed_up(client)
    body = json.dumps({"email": "squat@example.org"})
    response = client.post(
        "/_allauth/browser/v1/account/email", body, content_type="application/json"
    )
    assert response.status_code == 400
    assert not EmailAddress.objects.filter(email="squat@example.org").exists()
    user.refresh_from_db()
    assert user.email == "ada@example.org"


def test_a_member_can_ask_for_a_password_reset(client: Client) -> None:
    signed_up(client)
    client.logout()
    mail.outbox.clear()
    body = json.dumps({"email": "ada@example.org"})
    response = client.post(
        "/_allauth/browser/v1/auth/password/request", body, content_type="application/json"
    )
    assert response.status_code == 200
    (message,) = mail.outbox
    assert "http://127.0.0.1:5173/reset-password/" in str(message.body)


def test_a_reset_for_an_unknown_address_mails_nobody(client: Client) -> None:
    body = json.dumps({"email": "stranger@example.org"})
    response = client.post(
        "/_allauth/browser/v1/auth/password/request", body, content_type="application/json"
    )
    assert response.status_code == 200
    assert mail.outbox == []


def test_pending_invites_are_found_in_the_database(client: Client) -> None:
    from code_api.accounts import invites

    operator(client)
    invite(client)
    invite(client, email="grace@example.org")
    Invite.objects.filter(email="grace@example.org").update(expires_at=timezone.now())
    assert [pending.email for pending in invites.pending_invites()] == ["ada@example.org"]


def test_allauths_responses_name_a_user_by_public_id(client: Client) -> None:
    # #162: the integer key never leaves the database (M4A.1), allauth's payloads included.
    user = signed_up(client)
    session = client.get("/_allauth/browser/v1/auth/session").json()
    assert session["data"]["user"]["id"] == str(user.public_id)


def test_accepting_an_invite_needs_the_csrf_token() -> None:
    # #163: a third-party page cannot make a visitor accept; with the token, the next check is
    # the account (M8.1 D3).
    from code_api.accounts import invites

    _, token = invites.mint("ada@example.org", Role.AUTHOR, by=None)
    client = Client(enforce_csrf_checks=True)
    response = client.post(f"/api/invites/{token}/accept")
    assert (response.status_code, response.json()["code"]) == (403, "CA0110")
    client.cookies["csrftoken"] = "a" * 32
    response = client.post(f"/api/invites/{token}/accept", headers={"X-CSRFToken": "a" * 32})
    assert (response.status_code, response.json()["code"]) == (401, "CA0111")


def test_an_invite_needs_an_email_address(client: Client) -> None:
    operator(client)
    response = client.post(
        "/api/team/invites",
        {"email": "not an address", "role": "author"},
        content_type="application/json",
    )
    assert response.status_code == 422
    assert not Invite.objects.exists()


def test_a_superuser_has_one_verified_address() -> None:
    from allauth.account.models import EmailAddress

    user = User.objects.create_superuser("root@example.org", password=PASSWORD)
    (address,) = EmailAddress.objects.filter(user=user)
    assert (address.email, address.verified, address.primary) == ("root@example.org", True, True)


# M8.1 D3: an invite grants its role to the signed-in account with its address.


def an_invite(role: Role = Role.REVIEWER, email: str = "ada@example.org") -> str:
    from code_api.accounts import invites

    _, token = invites.mint(email, role, by=None)
    return token


def test_a_signed_in_learner_accepts_an_invite_to_their_address(client: Client) -> None:
    token = an_invite()
    user = learner(client)
    answer = client.post(f"/api/invites/{token}/accept")
    assert answer.status_code == 200 and answer.json()["user"]["role"] == "reviewer"
    user.refresh_from_db()
    assert user.role == Role.REVIEWER and Invite.objects.get().accepted_by == user
    assert client.get(f"/api/invites/{token}").json()["code"] == "CA0106"


def test_the_invites_address_matches_whatever_its_case(client: Client) -> None:
    token = an_invite(email="ada@example.org")
    learner(client, "Ada@Example.org")
    assert client.post(f"/api/invites/{token}/accept").status_code == 200


def test_accepting_signed_out_is_401_ca0111(client: Client) -> None:
    answer = client.post(f"/api/invites/{an_invite()}/accept")
    assert (answer.status_code, answer.json()["code"]) == (401, "CA0111")


def test_accepting_from_another_address_is_403_ca0112(client: Client) -> None:
    token = an_invite(email="ada@example.org")
    other = learner(client, "grace@example.org")
    answer = client.post(f"/api/invites/{token}/accept")
    assert (answer.status_code, answer.json()["code"]) == (403, "CA0112")
    other.refresh_from_db()
    assert other.role == "" and Invite.objects.get().accepted_at is None


def test_a_member_with_a_role_cannot_accept_409_ca0107(client: Client) -> None:
    token = an_invite(role=Role.OPERATOR, email="m@example.org")
    member = User.objects.create_user("m@example.org", role=Role.AUTHOR)
    client.force_login(member)
    answer = client.post(f"/api/invites/{token}/accept")
    assert (answer.status_code, answer.json()["code"]) == (409, "CA0107")
    member.refresh_from_db()
    assert member.role == Role.AUTHOR


def test_an_operator_may_invite_a_learners_address(client: Client) -> None:
    learner(Client())
    operator(client)
    response = client.post(
        "/api/team/invites",
        {"email": "ada@example.org", "role": "author"},
        content_type="application/json",
    )
    assert response.status_code == 201


def test_accepting_twice_at_once_grants_once(client: Client) -> None:
    from code_api.accounts import invites

    token = an_invite()
    user = learner(client)
    found = invites.find(token)
    assert found is not None
    invites.accept(found, user)
    with pytest.raises(invites.NotPending):
        invites.accept(found, user)
