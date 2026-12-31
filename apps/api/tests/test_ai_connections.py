"""A connection kind is a class, and the AI page's routes only route (AI kinds spec, A2, A4)."""

from typing import Any

import pytest
from cryptography.fernet import Fernet
from django.test import Client

from code_api import secrets
from code_api.accounts.models import User
from code_api.ai import gateway
from code_api.ai.connections import ConnectionKind
from code_api.ai.gateway import Completion
from code_api.ai.models import AICall, Connection, SiteSetting
from code_api.ai.resolve import Refused, Route, route_for
from code_api.ai.sites import SITES

pytestmark = pytest.mark.django_db
BASE = "/api/studio/ai"


@pytest.fixture(autouse=True)
def _clean(settings: Any) -> None:
    settings.CODE_AI_MODEL = None
    settings.CODE_AI_API_KEY = None
    settings.CODE_AI_BASE_URL = None
    settings.CODE_SETTINGS_KEY = Fernet.generate_key().decode()


@pytest.fixture
def operator(otto: User) -> Client:
    client = Client()
    client.force_login(otto)
    return client


def test_each_connection_kind_is_a_class() -> None:
    assert set(ConnectionKind.KINDS) == {kind for kind, _ in Connection.KINDS}


def test_each_kind_routes_as_it_did() -> None:
    plan = Connection(name="Plan", kind="chatgpt")
    local = Connection(name="Local", kind="self-hosted", endpoint="http://o:1/v1")
    hosted = Connection(name="H", kind="hosted")
    assert route_for(plan, "chatgpt/gpt-5") == Route("Plan", "chatgpt", "chatgpt/gpt-5", None, None)
    refused = route_for(plan, "openai/gpt-4o")
    assert isinstance(refused, Refused) and refused.code == "CA0401"
    assert route_for(local, "openai/q") == Route(
        "Local", "self-hosted", "openai/q", None, "http://o:1/v1"
    )
    missing = route_for(hosted, "openai/x")
    assert isinstance(missing, Refused) and missing.code == "CA0400"
    hosted.key_sealed = secrets.seal("sk-1234")
    keyed = route_for(hosted, "openai/x")
    assert isinstance(keyed, Route) and keyed.kind == "hosted" and keyed.api_key is not None


def test_a_test_records_one_call_through_the_gateway(
    operator: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    hosted = operator.post(
        f"{BASE}/connections",
        {"name": "H", "kind": "hosted", "key": "sk-1234"},
        content_type="application/json",
    ).json()["connections"][0]["id"]
    SiteSetting.objects.create(site="page-drafting", connection_id=hosted, model="openai/x")

    def down(route: Route, messages: list[dict[str, str]]) -> Completion:
        raise ConnectionError("refused")

    monkeypatch.setattr(gateway, "transport", down)
    tested = operator.post(f"{BASE}/connections/{hosted}/test", {}, content_type="application/json")
    assert tested.json()["connections"][0]["status"] == "refused"
    call = AICall.objects.get()
    assert (call.prompt_id, call.outcome, call.code, call.site) == (
        "connection-test",
        "failed",
        "CA0405",
        "default",
    )


def test_the_page_reads_in_the_same_queries_however_many_sites_are_set(
    operator: Client, django_assert_max_num_queries: Any
) -> None:
    plan = Connection.objects.create(name="Plan", kind="chatgpt")
    SiteSetting.objects.create(site="default", connection=plan, model="chatgpt/gpt-5")
    with django_assert_max_num_queries(8):
        assert operator.get(f"{BASE}/settings").status_code == 200
    for site in SITES[1:]:
        SiteSetting.objects.create(site=site.key, connection=plan, model="chatgpt/gpt-5")
    with django_assert_max_num_queries(8):
        assert operator.get(f"{BASE}/settings").status_code == 200


@pytest.mark.parametrize(
    ("call", "code"),
    [
        (("delete", "connections/999", None), "CA0415"),
        (("post", "connections/999/test", {}), "CA0415"),
        (("put", "connections/999", {"name": "x"}), "CA0415"),
        (("put", "sites/no-such", {}), "CA0413"),
    ],
)
def test_a_thing_there_is_not_is_refused_with_its_code(
    operator: Client, call: tuple[str, str, Any], code: str
) -> None:
    method, path, body = call
    answer = getattr(operator, method)(
        f"{BASE}/{path}", body or {}, content_type="application/json"
    )
    assert (answer.status_code, answer.json()["code"]) == (404, code)


def test_a_model_not_written_as_provider_slash_model_is_its_own_code(operator: Client) -> None:
    hosted = operator.post(
        f"{BASE}/connections",
        {"name": "H", "kind": "hosted", "key": "sk-1"},
        content_type="application/json",
    ).json()["connections"][0]["id"]
    refused = operator.put(
        f"{BASE}/sites/page-drafting",
        {"same_as_default": False, "connection": hosted, "model": "gpt6"},
        content_type="application/json",
    )
    assert (refused.status_code, refused.json()["code"]) == (422, "CA0414")
