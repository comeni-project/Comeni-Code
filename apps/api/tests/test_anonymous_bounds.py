"""#595: goal suggestion and the problem routes are bounded per address, as requests are, and a
capped call at a learners' site writes no record (AI kinds spec, A5)."""

import json
from typing import Any

import pytest
from django.test import Client

from code_api.ai import gateway
from code_api.ai.models import AICall, Connection, SiteSetting
from code_api.ai.routes import Refused

pytestmark = pytest.mark.django_db


def suggest(client: Client) -> Any:
    return client.post(
        "/api/goals/suggest", json.dumps({"query": "salmon"}), content_type="application/json"
    )


def test_goal_suggestion_is_bounded_per_address(client: Client) -> None:
    for _ in range(20):
        assert suggest(client).status_code != 429
    refused = suggest(client)
    assert (refused.status_code, refused.json()["code"]) == (429, "CA0601")


def test_the_problem_routes_share_one_bound_per_address(client: Client) -> None:
    for at in range(20):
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
