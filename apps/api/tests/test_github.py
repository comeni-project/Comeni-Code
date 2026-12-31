"""GitHub sign-up for anyone 13 or older (M8.1 D1, D2; first M4A.2). Needs Compose's Postgres.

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

from code_api.accounts.models import User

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
    "company": "Analytical Engines",
    "bio": "Enchantress of numbers",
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


def sign_in_with_github(client: Client, process: str = "login") -> str:
    """The browser's round trip: redirect to GitHub, then GitHub's callback. Returns where the
    browser is finally sent."""
    redirect = client.post(
        "/_allauth/browser/v1/auth/provider/redirect",
        {"provider": "github", "callback_url": CALLBACK, "process": process},
    )
    assert redirect.status_code == 302, redirect.content
    state = parse_qs(urlsplit(redirect["Location"]).query)["state"][0]
    callback = client.get(
        "/_allauth/accounts/github/login/callback/", {"code": "test-code", "state": state}
    )
    assert callback.status_code == 302, callback.content
    return str(callback["Location"])


def test_a_deactivated_members_github_signs_nobody_in(client: Client) -> None:
    client.post("/api/account/age")
    sign_in_with_github(client)
    User.objects.update(is_active=False)
    again = Client()
    sign_in_with_github(again)
    assert again.get("/api/me").json()["user"] is None
    assert User.objects.count() == 1


def test_only_what_is_used_of_a_github_profile_is_kept(client: Client) -> None:
    confirmed(client)
    for browser in (client, Client()):  # GitHub sends it again at every sign-in
        sign_in_with_github(browser)
        kept = SocialAccount.objects.get().extra_data
        assert kept == {"name": "Ada Lovelace", "login": "ada-l"}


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


def test_github_keeps_only_the_address_it_verified() -> None:
    # Final review: an unverified address listed on GitHub must never reach the account, where a
    # later password reset would mark it verified.
    client = Client()
    confirmed(client)
    listed = [*GITHUB_EMAILS, {"email": "victim@example.org", "primary": False, "verified": False}]
    with mock.patch(f"{__name__}.GITHUB_EMAILS", listed):
        sign_in_with_github(client)
    user = User.objects.get()
    assert user.email == "ada@personal.example"
    assert list(EmailAddress.objects.filter(user=user).values_list("email", flat=True)) == [
        "ada@personal.example"
    ]


def test_a_reset_verifies_only_the_accounts_own_address() -> None:
    from allauth.account.signals import password_reset

    user = User.objects.create_user("ada@example.org", password="x" * 12)
    EmailAddress.objects.create(user=user, email="ada@example.org", verified=False, primary=True)
    EmailAddress.objects.create(user=user, email="other@example.org", verified=False)
    password_reset.send(sender=User, request=None, user=user)
    verified = EmailAddress.objects.filter(user=user, verified=True).values_list("email", flat=True)
    assert list(verified) == ["ada@example.org"]


def test_a_fresh_github_sign_in_may_delete_the_account(client: Client) -> None:
    confirmed(client)
    sign_in_with_github(client)
    assert client.post("/api/account/delete").status_code == 204


def test_a_closed_site_makes_no_github_account_and_signs_a_linked_one_in(
    client: Client, settings: Any
) -> None:
    """Self-hosting part 5, A4; the unverified sign-up that would give way stays too."""
    squatter = User.objects.create_user("ada@personal.example", password="x" * 12)
    confirmed(client)
    settings.CODE_SIGN_UP = "closed"
    assert "error=" in sign_in_with_github(client)
    assert list(User.objects.all()) == [squatter]
    settings.CODE_SIGN_UP = "open"
    confirmed(client)
    sign_in_with_github(client)
    settings.CODE_SIGN_UP = "closed"
    again = Client()
    assert "error=" not in sign_in_with_github(again)
    assert again.get("/api/me").json()["user"] is not None
