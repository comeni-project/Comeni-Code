"""GitHub sign-up, only through an invite (spec M4A.2, M4A.3). Needs Compose's Postgres.

GitHub is never reached: the provider redirect and callback run through allauth's headless browser
API, and `get_requests_session` answers GitHub's token, profile and email endpoints from here.
"""

import json
from collections.abc import Iterator
from typing import Any
from unittest import mock
from urllib.parse import parse_qs, urlsplit

import pytest
from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.test import Client, override_settings

from code_api.accounts import invites
from code_api.accounts.models import User
from code_api.accounts.roles import Role

pytestmark = pytest.mark.django_db

PROVIDERS = {
    "github": {
        "APPS": [{"client_id": "Iv1.test", "secret": "test-secret"}],
        "SCOPE": ["read:user", "user:email"],
    }
}
CALLBACK = "http://127.0.0.1:5173/sign-in/done"
GITHUB_USER = {
    "id": 4242,
    "login": "ada-l",
    "name": "Ada Lovelace",
    "email": "ada@personal.example",
}
GITHUB_EMAILS = [{"email": "ada@personal.example", "primary": True, "verified": True}]


class _Response:
    def __init__(self, body: Any, status: int = 200) -> None:
        self.status_code = status
        self.headers = {"content-type": "application/json"}
        self.text = json.dumps(body)
        self.content = self.text.encode()
        self._body = body

    def json(self) -> Any:
        return self._body

    def raise_for_status(self) -> None:
        assert self.status_code < 400


class _GitHub:
    """A requests session that answers as GitHub would, and nothing else."""

    def __enter__(self) -> _GitHub:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def request(self, method: str, url: str, **kwargs: Any) -> _Response:
        assert url == "https://github.com/login/oauth/access_token", url
        return _Response({"access_token": "gho_test", "token_type": "bearer"})

    def get(self, url: str, **kwargs: Any) -> _Response:
        bodies = {
            "https://api.github.com/user": GITHUB_USER,
            "https://api.github.com/user/emails": GITHUB_EMAILS,
        }
        assert url in bodies, url
        return _Response(bodies[url])


@pytest.fixture(autouse=True)
def github() -> Iterator[None]:
    with (
        override_settings(SOCIALACCOUNT_PROVIDERS=PROVIDERS),
        mock.patch(
            "allauth.socialaccount.adapter.DefaultSocialAccountAdapter.get_requests_session",
            return_value=_GitHub(),
        ),
    ):
        yield


def sign_in_with_github(client: Client) -> str:
    """The browser's round trip: redirect to GitHub, then GitHub's callback. Returns where the
    browser is finally sent."""
    redirect = client.post(
        "/_allauth/browser/v1/auth/provider/redirect",
        {"provider": "github", "callback_url": CALLBACK, "process": "login"},
    )
    assert redirect.status_code == 302, redirect.content
    state = parse_qs(urlsplit(redirect["Location"]).query)["state"][0]
    callback = client.get(
        "/_allauth/accounts/github/login/callback/", {"code": "test-code", "state": state}
    )
    assert callback.status_code == 302, callback.content
    return str(callback["Location"])


def accepted_invite(client: Client, role: Role = Role.REVIEWER) -> None:
    invite, token = invites.mint("ada@example.org", role, by=None)
    assert client.post(f"/api/invites/{token}/accept").status_code == 200


def test_an_invite_signs_up_with_github_taking_its_email_and_role(client: Client) -> None:
    accepted_invite(client)
    assert sign_in_with_github(client).startswith(CALLBACK)
    user = User.objects.get()
    assert (user.email, user.role, user.name) == ("ada@example.org", Role.REVIEWER, "Ada Lovelace")
    account = SocialAccount.objects.get(user=user)
    assert (account.provider, account.uid) == ("github", "4242")
    assert account.extra_data["email"] == "ada@personal.example"  # GitHub's own address, kept
    assert client.get("/api/me").json()["user"]["email"] == "ada@example.org"
    assert client.get("/api/team/invites").status_code == 403  # a reviewer, signed in


def test_without_an_invite_github_creates_nothing(client: Client) -> None:
    sign_in_with_github(client)
    assert not User.objects.exists()
    assert not SocialAccount.objects.exists()
    assert client.get("/api/me").json() == {"user": None}


def test_a_linked_account_signs_in_without_an_invite(client: Client) -> None:
    accepted_invite(client, Role.AUTHOR)
    sign_in_with_github(client)
    client.logout()
    again = Client()
    sign_in_with_github(again)
    assert User.objects.count() == 1
    assert again.get("/api/me").json()["user"]["role"] == "author"


def test_one_invite_makes_one_account_by_github(client: Client) -> None:
    # #161: GitHub sign-up spends the invite, so the link cannot make a second account.
    invite, token = invites.mint("ada@example.org", Role.AUTHOR, by=None)
    client.post(f"/api/invites/{token}/accept")
    sign_in_with_github(client)
    assert Client().post(f"/api/invites/{token}/accept").status_code == 410
    invite.refresh_from_db()
    assert invite.accepted_by == User.objects.get()


def test_a_deactivated_members_github_signs_nobody_in(client: Client) -> None:
    accepted_invite(client)
    sign_in_with_github(client)
    User.objects.update(is_active=False)
    again = Client()
    sign_in_with_github(again)
    assert again.get("/api/me").json() == {"user": None}
    assert User.objects.count() == 1


# M8.1: learners sign up with GitHub after confirming 13 or older; GitHub's verified address is
# the account's, and never one a verified account already holds.


def confirmed(client: Client) -> None:
    assert client.post("/api/account/age").status_code == 204


def test_github_sign_up_needs_the_confirmation_first(client: Client) -> None:
    where = sign_in_with_github(client)
    assert "error=" in where
    assert not User.objects.exists() and not SocialAccount.objects.exists()


def test_github_sign_up_after_the_confirmation_makes_a_verified_learner(client: Client) -> None:
    confirmed(client)
    assert "error=" not in sign_in_with_github(client)
    user = User.objects.get()
    assert (user.email, user.role) == ("ada@personal.example", "")
    assert user.age_confirmed_at is not None
    assert EmailAddress.objects.get(user=user).verified
    assert client.get("/api/me").json()["user"]["email"] == "ada@personal.example"


def test_github_without_a_verified_address_is_refused(client: Client) -> None:
    confirmed(client)
    with mock.patch.dict(GITHUB_EMAILS[0], {"verified": False}):
        where = sign_in_with_github(client)
    assert "error=" in where and not User.objects.exists()


def test_github_never_takes_over_a_verified_account(client: Client) -> None:
    owner = User.objects.create_user("ada@personal.example", password="x" * 12)
    EmailAddress.objects.create(user=owner, email=owner.email, verified=True, primary=True)
    confirmed(client)
    assert "error=" in sign_in_with_github(client)
    assert list(User.objects.all()) == [owner] and not SocialAccount.objects.exists()


def test_github_replaces_an_unverified_account_with_its_address(client: Client) -> None:
    squatter = User.objects.create_user("ada@personal.example", password="x" * 12)
    EmailAddress.objects.create(user=squatter, email=squatter.email, verified=False, primary=True)
    confirmed(client)
    assert "error=" not in sign_in_with_github(client)
    user = User.objects.get()
    assert user.pk != squatter.pk and SocialAccount.objects.get().user == user


def test_an_existing_github_user_signs_in_without_the_confirmation(client: Client) -> None:
    confirmed(client)
    sign_in_with_github(client)
    again = Client()
    assert "error=" not in sign_in_with_github(again)
    assert User.objects.count() == 1 and again.get("/api/me").json()["user"] is not None


def test_the_age_confirmation_needs_the_csrf_token() -> None:
    strict = Client(enforce_csrf_checks=True)
    answer = strict.post("/api/account/age")
    assert answer.status_code == 403 and answer.json()["code"] == "CA0114"
