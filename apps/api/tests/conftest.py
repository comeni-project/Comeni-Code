"""Shared for the API's tests."""

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from django.core.cache import cache
from django.test import override_settings
from places import SALMON
from writes import guarding

from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.content.index import rebuild_index
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft
from code_schema import Level, Resource
from code_schema.edits import SetResources

LOCAL_CACHE = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}


@pytest.fixture(autouse=True)
def _each_table_written_by_its_app(request: pytest.FixtureRequest) -> Iterator[None]:
    """Part 10 spec, A6: a write to another app's table fails the test that made it."""
    planted = request.node.get_closest_marker("plants_a_foreign_write")
    if planted or (
        "db" not in request.fixturenames and not request.node.get_closest_marker("django_db")
    ):
        yield
        return
    with guarding() as guard:
        yield
    assert guard.found == [], guard.found


@pytest.fixture(autouse=True)
def _a_cache_per_test() -> Iterator[None]:
    """allauth's rate limits live in the cache. Settings put it in Redis, shared by every worker
    (#161); a test gets its own empty one, so no run's counts reach another."""
    with override_settings(CACHES=LOCAL_CACHE):
        cache.clear()
        yield


@pytest.fixture(autouse=True)
def _set_by_the_page(settings: Any) -> None:
    """What the Settings page sets is not set in files, whatever a developer's `.env` says; but
    sign-up is open, as most tests that make an account want it."""
    settings.CODE_RUN_BY = settings.CODE_SMTP_HOST = settings.CODE_GITHUB_CLIENT_ID = None
    settings.CODE_CONTENT_PACKAGES = None
    settings.CODE_SIGN_UP = "open"


@pytest.fixture(autouse=True)
def _landing_off(settings: Any) -> None:
    """The GitHub App is off unless a test turns it on: a developer's `.env` may set it, and the
    follower would then read GitHub instead of the folder a test names (#337)."""
    settings.CODE_GITHUB_APP = None


@pytest.fixture(autouse=True)
def _no_model_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test reaches a model (M5G.1, #460): LiteLLM's completion fails the test, which a fake
    transport or a test's own completion replaces. pytest.fail is not an Exception, so the
    gateway cannot turn it into a refusal."""
    import litellm

    def reached(**asked: Any) -> Any:
        pytest.fail(f"a test reached the network through the gateway: {asked.get('model')}")

    monkeypatch.setattr(litellm, "completion", reached)


@pytest.fixture
def indexed(db: None) -> None:
    """The index, built from the Salmon fixtures: `pytest.mark.usefixtures("indexed")`."""
    rebuild_index(SALMON)


# ── Review (M4.5): three members and a draft ready to submit ─────────────────────────────────────


@pytest.fixture
def ada() -> User:
    return User.objects.create_user("ada@example.org", role=Role.AUTHOR)


@pytest.fixture
def grace() -> User:
    return User.objects.create_user("grace@example.org", role=Role.REVIEWER)


@pytest.fixture
def otto() -> User:
    return User.objects.create_user("otto@example.org", role=Role.OPERATOR)


READING = Resource(
    kind="reading",
    provider="openstax",
    url="https://openstax.org/books/biology-2e/pages/17-1",
    covers="How fragments are read from transcripts.",
    licence="CC BY 4.0",
    display="link",
    level=Level.FOUNDATIONS,
)


@pytest.fixture
def ready() -> Callable[[User], Draft]:
    """TPM's draft at revision 2, with a resource, so its checklist passes; TPM's index must be
    built. Its questions are TPM's exam pool of four, and no try questions."""

    def make(by: User) -> Draft:
        draft = drafts.open_existing("tpm", by=by)
        drafts.save(
            draft,
            based_on=1,
            edit=SetResources(resources=tuple([READING])),
            by=by,
        )
        return draft

    return make
