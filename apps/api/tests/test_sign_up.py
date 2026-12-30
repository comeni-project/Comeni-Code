"""Anyone 13 or older signs up, and an email account confirms a mailed code (M8.1 D1, D2)."""

import json
import re
from typing import Any

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.core.cache import cache
from django.test import Client, RequestFactory

from code_api.accounts.models import User

pytestmark = pytest.mark.django_db

AUTH = "/_allauth/browser/v1/auth"
PASSWORD = "correct horse battery staple"


def post(client: Client, path: str, body: dict[str, Any]) -> Any:
    return client.post(f"{AUTH}{path}", json.dumps(body), content_type="application/json")


def sign_up(client: Client, email: str = "ada@example.org", **extra: Any) -> Any:
    body = {"email": email, "password": PASSWORD, "thirteen_or_older": True, **extra}
    return post(client, "/signup", body)


def mailed_code() -> str:
    (code,) = re.findall(r"^(\d{6})$", str(mail.outbox[-1].body), re.MULTILINE)
    return str(code)


def pending(response: Any) -> set[str]:
    return {flow["id"] for flow in response.json()["data"]["flows"] if flow.get("is_pending")}


@pytest.mark.parametrize(("password", "status"), [("nine-char", 400), ("ten--chars", 401)])
def test_a_password_has_at_least_ten_characters(client: Client, password: str, status: int) -> None:
    # As the page says (#559); 401 is allauth's "now verify your email".
    assert sign_up(client, password=password).status_code == status


def test_a_visitor_signs_up_and_must_enter_the_mailed_code(client: Client) -> None:
    answer = sign_up(client)
    assert answer.status_code == 401 and pending(answer) == {"verify_email"}
    assert len(mail.outbox) == 1
    verified = post(client, "/email/verify", {"key": mailed_code()})
    assert verified.status_code == 200 and verified.json()["meta"]["is_authenticated"]
    user = User.objects.get(email="ada@example.org")
    assert user.role == "" and user.age_confirmed_at is not None


@pytest.mark.parametrize("box", [False, None])
def test_sign_up_without_the_box_is_refused(client: Client, box: bool | None) -> None:
    extra = {} if box is None else {"thirteen_or_older": box}
    body = {"email": "ada@example.org", "password": PASSWORD, **extra}
    assert post(client, "/signup", body).status_code == 400
    assert not User.objects.exists()


def test_an_unverified_account_cannot_sign_in(client: Client) -> None:
    sign_up(client)
    # Later, past allauth's one-mail-per-10-seconds limit: signing in mails a fresh code.
    cache.clear()
    other = Client()
    answer = post(other, "/login", {"email": "ada@example.org", "password": PASSWORD})
    assert answer.status_code == 401 and pending(answer) == {"verify_email"}
    assert not answer.json()["meta"]["is_authenticated"]


def test_a_password_reset_verifies_an_unverified_account(client: Client) -> None:
    sign_up(client)
    other = Client()
    mail.outbox.clear()
    assert post(other, "/password/request", {"email": "ada@example.org"}).status_code == 200
    (key,) = re.findall(r"/set-password#([^\s]+)", str(mail.outbox[-1].body))
    new = "another horse battery staple"
    post(other, "/password/reset", {"key": key, "password": new})
    assert EmailAddress.objects.get(email="ada@example.org").verified
    signed = post(Client(), "/login", {"email": "ada@example.org", "password": new})
    assert signed.status_code == 200


def test_allauth_counts_the_address_nginx_saw() -> None:
    from allauth.core.internal.httpkit import get_client_ip

    # The project's own setting, read from CODE_TRUSTED_PROXY_COUNT (default 1).
    request = RequestFactory().get("/", HTTP_X_FORWARDED_FOR="203.0.113.9, 198.51.100.7")
    assert get_client_ip(request) == "198.51.100.7"


def test_without_a_proxy_header_allauth_reads_the_socket() -> None:
    from allauth.core.internal.httpkit import get_client_ip

    assert get_client_ip(RequestFactory().get("/", REMOTE_ADDR="192.0.2.4")) == "192.0.2.4"


def test_allauth_sends_sign_up_to_the_sign_up_page(settings: Any) -> None:
    assert settings.HEADLESS_FRONTEND_URLS["account_signup"].endswith("/sign-up")


def test_a_closed_site_signs_nobody_up_by_email(client: Client, settings: Any) -> None:
    """Self-hosting part 5, A4."""
    settings.CODE_SIGN_UP = "closed"
    assert sign_up(client).status_code == 403
    assert not User.objects.exists()
    assert client.get("/api/me").json()["site"]["sign_up"] is False
