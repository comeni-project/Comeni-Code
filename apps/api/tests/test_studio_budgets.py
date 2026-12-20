"""What a Studio request may cost (one-representation spec, N7). Counted, not timed, so a slow
machine fails nothing: queries, and how often a body of Markdown is read."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from code_api.accounts.models import User
from code_api.content.index import rebuild_index
from code_api.studio import drafts
from code_api.studio.models import Draft
from code_schema import blocks, edits, exam, node

pytestmark = pytest.mark.django_db

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "salmon"


@pytest.fixture
def budget(monkeypatch: pytest.MonkeyPatch) -> Callable[..., Any]:
    """`with budget(queries=…, reads=…)`: the work inside may cost no more."""
    reads = 0
    read = blocks.parse_blocks

    def counted(*args: Any, **kwargs: Any) -> Any:
        nonlocal reads
        reads += 1
        return read(*args, **kwargs)

    for module in (blocks, node, exam, edits):
        monkeypatch.setattr(module, "parse_blocks", counted)

    @contextmanager
    def held(*, queries: int, reads: int) -> Iterator[None]:
        before = counted_reads()
        with CaptureQueriesContext(connection) as made:
            yield
        spent = counted_reads() - before
        assert len(made) <= queries, f"{len(made)} queries, and {spent} reads of a body"
        assert spent <= reads, f"{spent} reads of a body"

    def counted_reads() -> int:
        return reads

    return held


def signed_in(user: User) -> Client:
    client = Client()
    client.force_login(user)
    return client


def url(draft: Draft, path: str = "") -> str:
    return f"/api/studio/drafts/{draft.public_id}{path}"


@pytest.fixture
def tpm(ada: User, ready: Callable[[User], Draft]) -> Draft:
    rebuild_index(FIXTURES)
    return ready(ada)


@pytest.fixture
def submitted(ada: User, tpm: Draft) -> Draft:
    answer = signed_in(ada).post(
        url(tpm, "/submit"), {"revision": 2}, content_type="application/json"
    )
    assert answer.status_code == 200, answer.content
    return tpm


def test_opening_a_review(budget: Any, grace: User, submitted: Draft) -> None:
    client = signed_in(grace)
    with budget(queries=22, reads=30):
        assert client.get(url(submitted, "/review")).status_code == 200


def test_approving_one_block(budget: Any, grace: User, submitted: Draft) -> None:
    client = signed_in(grace)
    body = {"revision": 2, "verdicts": [{"key": "block/0", "verdict": "approved"}]}
    with budget(queries=38, reads=30):
        answer = client.put(
            url(submitted, "/review/verdicts"), body, content_type="application/json"
        )
    assert answer.status_code == 200, answer.content


def test_the_queue(budget: Any, grace: User, submitted: Draft) -> None:
    client = signed_in(grace)
    with budget(queries=13, reads=25):
        assert client.get("/api/studio/review").status_code == 200


def test_the_checklist(budget: Any, ada: User, tpm: Draft) -> None:
    client = signed_in(ada)
    with budget(queries=24, reads=32):
        assert client.get(url(tpm, "/checklist")).status_code == 200


def test_a_save(budget: Any, ada: User, tpm: Draft) -> None:
    client = signed_in(ada)
    with budget(queries=30, reads=60):
        answer = client.patch(
            url(tpm, "/fields"),
            {"revision": drafts.latest(tpm).number, "minutes": 21},
            content_type="application/json",
        )
    assert answer.status_code == 200, answer.content
