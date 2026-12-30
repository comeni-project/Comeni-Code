"""What an operator did to an account stands, whatever else was under way (self-hosting part 5;
#648 to #652). Needs Compose's Postgres and Redis."""

import json
import threading
import time
from typing import Any
from unittest import mock

import pytest
from allauth.account.forms import default_token_generator
from allauth.account.models import EmailAddress
from allauth.account.utils import user_pk_to_url_str
from allauth.socialaccount.models import SocialAccount
from django.db import connection, transaction
from django.test import Client, override_settings

from code_api.accounts import access, account, account_api
from code_api.accounts.access import NotSignedIn
from code_api.accounts.adapter import AccountAdapter
from code_api.accounts.models import User
from code_api.learning import evidence
from code_api.learning.models import Evidence

RESET = "/_allauth/browser/v1/auth/password/reset"
PASSWORD = "a long new password"


def key(user: User) -> str:
    return f"{user_pk_to_url_str(user)}-{default_token_generator.make_token(user)}"


def verified(user: User) -> User:
    EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
    return user


def reset(client: Client, link: str, password: str = PASSWORD) -> Any:
    body = json.dumps({"key": link, "password": password})
    return client.post(RESET, body, content_type="application/json")


def meanwhile(**changed: object) -> Any:
    """The account changes after the link was checked and before the password is written."""
    real = AccountAdapter.set_password

    def late(self: AccountAdapter, user: User, password: str) -> None:
        User.objects.filter(pk=user.pk).update(**changed)
        real(self, user, password)

    return mock.patch.object(AccountAdapter, "set_password", late)


@pytest.mark.django_db
def test_a_reset_writes_the_password_and_nothing_else(ada: User) -> None:
    verified(ada)
    with meanwhile(role="reviewer", name="Ada L"):
        assert reset(Client(), key(ada)).status_code == 401  # set: now sign in
    ada.refresh_from_db()
    assert (ada.role, ada.name, ada.check_password(PASSWORD)) == ("reviewer", "Ada L", True)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "changed", [{"is_active": False}, {"password": "!used"}, {"link_count": 1}]
)
def test_a_reset_under_way_is_refused_once_the_account_is_stopped_or_the_link_used(
    ada: User, changed: dict[str, object]
) -> None:
    verified(ada)
    with meanwhile(**changed):
        answer = reset(Client(), key(ada))
    assert answer.status_code == 400
    assert answer.json()["errors"][0]["param"] == "key"
    ada.refresh_from_db()
    assert not ada.check_password(PASSWORD)
    assert ada.is_active is changed.get("is_active", True)


@pytest.mark.django_db
def test_changing_ones_own_password_undoes_nothing_either(ada: User) -> None:
    verified(ada).set_password("the first password")
    ada.save()
    client = Client()
    client.force_login(ada, "allauth.account.auth_backends.AuthenticationBackend")
    body = json.dumps({"current_password": "the first password", "new_password": PASSWORD})
    with meanwhile(role="reviewer"):
        client.post(
            "/_allauth/browser/v1/account/password/change", body, content_type="application/json"
        )
    ada.refresh_from_db()
    assert (ada.role, ada.check_password(PASSWORD)) == ("reviewer", True)
    assert client.get("/api/me").json()["user"] is not None


@pytest.mark.django_db
def test_a_deleted_account_is_found_by_no_action(ada: User, otto: User) -> None:
    client = Client()
    client.force_login(otto)
    account.anonymise(ada)
    at = f"/api/people/{ada.public_id}"
    role = client.post(f"{at}/role", {"role": "operator"}, content_type="application/json")
    assert (role.status_code, client.post(f"{at}/deactivate").status_code) == (404, 404)
    ada.refresh_from_db()
    assert ada.role == ""


@pytest.mark.django_db
def test_a_browser_signed_in_before_a_deactivation_stays_signed_out(ada: User, otto: User) -> None:
    hers, his = Client(), Client()
    hers.force_login(ada)
    his.force_login(otto)
    assert his.post(f"/api/people/{ada.public_id}/deactivate").status_code == 200
    User.objects.filter(pk=ada.pk).update(is_active=True)
    assert hers.get("/api/me").json()["user"] is None


def _in_a_thread(run: Any) -> tuple[threading.Thread, list[object]]:
    seen: list[object] = []

    def body() -> None:
        try:
            seen.append(run())
        except Exception as error:
            seen.append(error)
        finally:
            connection.close()

    thread = threading.Thread(target=body)
    thread.start()
    return thread, seen


@pytest.mark.django_db(transaction=True)
def test_answers_sent_while_an_account_is_deleted_are_not_kept(ada: User) -> None:
    entry = {"id": "0192f0c1-0000-7000-8000-000000000001", "node": "tpm", "kind": "known"}
    batch = evidence.read([entry])
    with transaction.atomic():
        account.anonymise(ada)
        sending, seen = _in_a_thread(lambda: evidence.store(ada, batch))
        time.sleep(0.3)
        assert sending.is_alive()  # it waits for the deletion
    sending.join(5)
    assert isinstance(seen[0], NotSignedIn)
    assert not Evidence.objects.exists()


@pytest.mark.django_db
def test_linking_a_github_account_is_refused(ada: User) -> None:
    import test_github as gh

    client = Client()
    client.force_login(ada, "allauth.account.auth_backends.AuthenticationBackend")
    with (
        mock.patch.object(gh, "GITHUB_USER", {**gh.GITHUB_USER, "id": 1}),
        mock.patch(
            "allauth.socialaccount.adapter.DefaultSocialAccountAdapter.get_requests_session",
            return_value=gh._GitHub(),
        ),
        override_settings(SOCIALACCOUNT_PROVIDERS=gh.PROVIDERS),
    ):
        where = gh.sign_in_with_github(client, process="connect")
    assert "error=" in where
    assert not SocialAccount.objects.exists()


@pytest.mark.django_db
def test_a_rename_under_way_gives_a_deleted_account_no_name(ada: User) -> None:
    client = Client()
    client.force_login(ada)
    real = access.member

    def late(request: Any) -> User:
        user = real(request)
        account.anonymise(User.objects.get(pk=user.pk))
        return user

    with mock.patch.object(account_api, "member", late):
        answer = client.patch("/api/account", {"name": "Ada"}, content_type="application/json")
    assert answer.status_code == 401
    ada.refresh_from_db()
    assert ada.name == ""
