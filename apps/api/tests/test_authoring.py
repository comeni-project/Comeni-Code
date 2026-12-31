"""A site that follows published packages offers no writing (self-hosting part 4, P9)."""

import json
import re
from collections.abc import Iterator
from typing import Any

import pytest
from django.core.cache import cache
from django.test import Client

from code_api.accounts.models import User
from code_api.api import api, mount
from code_api.mounts import Mount

pytestmark = pytest.mark.django_db

# Every address that is only for writing lessons. A new route is not here until someone says so.
WRITING = (
    "/api/requests",
    "/api/studio/assistant",
    "/api/studio/drafts",
    "/api/studio/figure-kits",
    "/api/studio/github",
    "/api/studio/implementing",
    "/api/studio/index",
    "/api/studio/landings",
    "/api/studio/problem-kits",
    "/api/studio/question-kits",
    "/api/studio/requests",
    "/api/studio/review",
    "/api/studio/skeletons",
)


@pytest.fixture
def learners_site(settings: Any) -> None:
    settings.CODE_GITHUB_APP = settings.CODE_CONTENT_ROOT = None
    settings.CODE_CONTENT_PACKAGES = "files"


@pytest.fixture
def writing_site(settings: Any) -> None:
    settings.CODE_CONTENT_PACKAGES = None


def routes() -> Iterator[tuple[str, str]]:
    for path, methods in api.get_openapi_schema()["paths"].items():
        for method in methods:
            yield method, path


def code(method: str, path: str) -> str | None:
    """What a stranger's call is refused with, if anything."""
    cache.clear()  # no rate limit is met
    where = re.sub(r"\{[^}]+\}", "1", path)
    answer = getattr(Client(raise_request_exception=False), method)(where)
    try:
        body = json.loads(answer.content)
    except ValueError:
        return None
    return body.get("code") if isinstance(body, dict) else None


def is_writing(path: str) -> bool:
    return any(path == root or path.startswith(f"{root}/") for root in WRITING)


def test_every_writing_route_is_refused_before_asking_who_calls(learners_site: None) -> None:
    refused = {(method, path) for method, path in routes() if code(method, path) == "CA0118"}
    assert refused == {(method, path) for method, path in routes() if is_writing(path)}
    assert all(any(path.startswith(root) for _, path in refused) for root in WRITING)


def test_no_route_is_refused_where_lessons_are_written(writing_site: None) -> None:
    assert [path for method, path in routes() if code(method, path) == "CA0118"] == []


def test_the_refusal_says_where_lessons_are_written(otto: User, learners_site: None) -> None:
    client = Client()
    client.force_login(otto)
    answer = client.get("/api/studio/drafts")
    assert (answer.status_code, answer.json()["detail"]) == (
        404,
        "Lessons are written on another site.",
    )


def test_a_router_must_say_whether_it_is_for_writing() -> None:
    with pytest.raises(TypeError, match="writing"):
        Mount("/x", "code_api.health.api.router")  # type: ignore[call-arg]
    with pytest.raises(AttributeError):
        mount(api, ("/x", "code_api.health.api.router"))  # type: ignore[arg-type]


def test_me_says_whether_lessons_are_written_here(settings: Any, writing_site: None) -> None:
    assert Client().get("/api/me").json()["site"]["authoring"] is True
    settings.CODE_CONTENT_PACKAGES = "files"
    assert Client().get("/api/me").json()["site"]["authoring"] is False


def test_the_ai_page_holds_only_what_the_site_can_use(otto: User, learners_site: None) -> None:
    client = Client()
    client.force_login(otto)
    sites = client.get("/api/studio/ai/settings").json()["sites"]
    assert [site["key"] for site in sites] == ["default", "goal-suggestions", "connecting-text"]
    body = {"same_as_default": True}
    put = client.put("/api/studio/ai/sites/page-drafting", body, content_type="application/json")
    assert (put.status_code, put.json()["code"]) == (404, "CA0118")
    kept = client.put("/api/studio/ai/sites/connecting-text", body, content_type="application/json")
    assert kept.status_code == 200
