"""What a Studio request may cost (one-representation spec, N7). Counted, not timed, so a slow
machine fails nothing: queries, and how often a body of Markdown is read.
One of each is whether lessons are written here, which an operator may change (settings 3)."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from places import SALMON

from code_api.accounts.models import User
from code_api.content.index import rebuild_index
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft
from code_schema import body, edits, exam, node

pytestmark = pytest.mark.django_db


@pytest.fixture
def budget(monkeypatch: pytest.MonkeyPatch) -> Callable[..., Any]:
    """`with budget(queries=…, reads=…)`: the work inside may cost no more."""
    reads = 0
    read = body.parse_blocks

    def counted(*args: Any, **kwargs: Any) -> Any:
        nonlocal reads
        reads += 1
        return read(*args, **kwargs)

    for module in (body, node, exam, edits):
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
    rebuild_index(SALMON)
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
    with budget(queries=14, reads=30):
        assert client.get(url(submitted, "/review")).status_code == 200


def test_approving_one_block(budget: Any, grace: User, submitted: Draft) -> None:
    client = signed_in(grace)
    body = {"revision": 2, "verdicts": [{"key": "block/0", "verdict": "approved"}]}
    with budget(queries=30, reads=30):
        answer = client.put(
            url(submitted, "/review/verdicts"), body, content_type="application/json"
        )
    assert answer.status_code == 200, answer.content


def test_the_queue(budget: Any, grace: User, submitted: Draft) -> None:
    client = signed_in(grace)
    with budget(queries=10, reads=25):
        assert client.get("/api/studio/review").status_code == 200


def test_the_checklist(budget: Any, ada: User, tpm: Draft) -> None:
    client = signed_in(ada)
    with budget(queries=8, reads=32):
        assert client.get(url(tpm, "/checklist")).status_code == 200


def test_a_save(budget: Any, ada: User, tpm: Draft) -> None:
    client = signed_in(ada)
    with budget(queries=30, reads=60):
        answer = client.post(
            url(tpm, "/edits"),
            {"revision": drafts.latest(tpm).number, "edit": {"kind": "set-fields", "minutes": 21}},
            content_type="application/json",
        )
    assert answer.status_code == 200, answer.content


@pytest.fixture
def graphs(ada: User) -> Draft:
    rebuild_index(SALMON)
    return drafts.open_existing("de-bruijn-graphs", by=ada)


def _dry(client: Any, draft: Draft, edit: dict[str, Any]) -> Any:
    body = {"revision": drafts.latest(draft).number, "edit": edit, "dry_run": True}
    return client.post(url(draft, "/edits"), body, content_type="application/json")


def test_a_figure_dry_run(budget: Any, ada: User, graphs: Draft) -> None:
    """Part 8 spec, K7: what the composer asks as an author pauses costs no more than a save."""
    node, _ = drafts.node_of(graphs)
    assert node is not None
    figure = next(f for f in node.figures if f.stem == "read-tiling")
    client = signed_in(ada)
    with budget(queries=30, reads=60):
        answer = _dry(
            client, graphs, {"kind": "set-figure", "stem": figure.stem, "text": figure.text}
        )
    assert answer.status_code == 200 and answer.json()["saves"] is True, answer.content


def test_a_problem_dry_run(budget: Any, ada: User, graphs: Draft) -> None:
    """Its 20-seed self-test runs too; the budget holds what is read, not the kit's work."""
    node, _ = drafts.node_of(graphs)
    assert node is not None and node.problem is not None
    client = signed_in(ada)
    with budget(queries=30, reads=60):
        answer = _dry(client, graphs, {"kind": "set-problem", "text": node.problem.text})
    assert answer.status_code == 200 and answer.json()["saves"] is True, answer.content


def test_a_drafts_page(budget: Any, ada: User, tpm: Draft) -> None:
    """Drafts, review and landing on one page (part 10 spec, A4): its latest revision read once,
    and its savers apart, so the bytes no longer grow with its saves (the second audit)."""
    client = signed_in(ada)
    with budget(queries=10, reads=10):
        assert client.get(url(tpm)).status_code == 200
