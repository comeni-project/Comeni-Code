"""The release's number, on every answer (self-hosting part 6, L2)."""

import pytest
from django.test import Client, override_settings

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("path", ["/api/me", "/api/account", "/api/nowhere"])
@override_settings(CODE_RELEASE=7)
def test_every_answer_says_the_release(client: Client, path: str) -> None:
    assert client.get(path)["Comeni-Code-Release"] == "7"


@override_settings(CODE_RELEASE=0)
def test_development_says_none(client: Client) -> None:
    assert "Comeni-Code-Release" not in client.get("/api/me")
