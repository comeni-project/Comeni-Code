"""#595: goal suggestion and the problem routes are bounded per address, as requests are, and a
capped call at a learners' site writes no record (AI kinds spec, A5)."""

import json
from typing import Any

import pytest
from django.test import Client
from places import SALMON

from code_api.ai import gateway
from code_api.ai.gateway import Completion
from code_api.ai.models import AICall, Connection, SiteSetting
from code_api.ai.routes import Refused
from code_api.content.index import rebuild_index

pytestmark = pytest.mark.django_db


def suggest(client: Client) -> Any:
    return client.post(
        "/api/goals/suggest", json.dumps({"query": "salmon"}), content_type="application/json"
    )


def test_past_its_bound_goal_suggestion_is_plain_search(
    client: Client, settings: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#595, as refined: the bound is on the model, so the page stays whole (invariant 8)."""
    settings.CODE_AI_MODEL = None
    rebuild_index(SALMON, commit="bounds")
    local = Connection.objects.create(name="Local", kind="self-hosted", endpoint="http://l/v1")
    SiteSetting.objects.create(
        site="default", same_as_default=False, connection=local, model="openai/x"
    )
    asked: list[object] = []

    def answer(route: Any, messages: Any) -> Completion:
        asked.append(route)
        return Completion('{"ids": ["salmon"]}', 1, 1, None)

    monkeypatch.setattr(gateway, "transport", answer)
    for _ in range(20):
        assert suggest(client).status_code == 200
    past = suggest(client)
    assert past.status_code == 200 and past.json()["results"][0]["id"] == "salmon"
    assert len(asked) == 20  # the 21st asked no model


def test_the_problem_routes_share_one_bound_per_address(client: Client) -> None:
    for at in range(120):
        if at % 2:
            answered = client.get("/api/nodes/nope/problem/dataset", {"seed": "1", "version": "v"})
        else:
            answered = client.post(
                "/api/nodes/nope/problem/answer",
                json.dumps({"seed": "1", "version": "v", "answer": "x"}),
                content_type="application/json",
            )
        assert answered.status_code != 429
    refused = client.get("/api/nodes/nope/problem/dataset", {"seed": "1", "version": "v"})
    assert refused.status_code == 429


def _capped(site: str, settings: Any) -> None:
    settings.CODE_AI_MODEL = None
    local = Connection.objects.create(name="Local", kind="self-hosted", endpoint="http://l/v1")
    SiteSetting.objects.create(
        site="default", same_as_default=False, connection=local, model="openai/x"
    )
    SiteSetting.objects.create(site=site, cap=0)


def test_a_capped_learners_call_writes_no_record(settings: Any) -> None:
    _capped("goal-suggestions", settings)
    refused = gateway.call("goal-suggestions", [], by=None, prompt_id="goal-suggestions@1")
    assert isinstance(refused, Refused) and refused.code == "CA0404"
    assert refused.call_id is None and not AICall.objects.exists()


def test_a_capped_authors_call_is_still_recorded(settings: Any, ada: Any) -> None:
    _capped("page-drafting", settings)
    refused = gateway.call("page-drafting", [], by=ada, prompt_id="draft-block@1")
    assert isinstance(refused, Refused) and refused.code == "CA0404"
    assert AICall.objects.get().outcome == "capped"


@pytest.mark.parametrize(
    ("proxies", "seen"), [(1, "198.51.100.7"), (2, "203.0.113.9")], ids=["nginx", "one before it"]
)
def test_our_limits_find_the_client_as_allauths_do(settings: Any, proxies: int, seen: str) -> None:
    """#611: behind an outer proxy the last address is the proxy's, and everyone shared it."""
    from allauth.account.adapter import get_adapter
    from django.test import RequestFactory

    from code_api import rates

    settings.ALLAUTH_TRUSTED_PROXY_COUNT = proxies
    request = RequestFactory().get("/", HTTP_X_FORWARDED_FOR="203.0.113.9, 198.51.100.7")
    assert rates.client_address(request) == get_adapter().get_client_ip(request) == seen


def test_signed_in_people_are_counted_one_by_one(client: Client) -> None:
    """H5: twenty people in one lab share its address, never its limit."""
    from code_api.accounts.models import User

    def ask(by: Client) -> int:
        url = "/api/nodes/nope/problem/dataset"
        return int(by.get(url, {"seed": "1", "version": "v"}).status_code)

    ada, ben = Client(), Client()
    ada.force_login(User.objects.create_user("ada@example.org", "x"))
    ben.force_login(User.objects.create_user("ben@example.org", "x"))
    assert 429 not in {ask(ada) for _ in range(120)}
    assert ask(ada) == 429
    assert ask(ben) != 429 and ask(client) != 429
