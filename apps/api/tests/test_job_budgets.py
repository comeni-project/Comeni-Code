"""A list of runs costs the same queries for one row as for many (part 9's final review): a
subject's word comes from its job, so every list fetches the job with its rows."""

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from github_stub import APP
from places import SALMON

from code_api.assist.services import DraftProposal
from code_api.content.index import rebuild_index
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft
from code_api.jobs import lifecycle
from code_api.requests import _grouping as request_grouping
from code_api.requests.services import SkeletonImport


def _made(title: str, description: str, **kwargs: Any) -> Any:
    """A request made as any maker makes one."""
    from code_api.requests.services import open_request

    return open_request(title, description, **kwargs)[0]


pytestmark = pytest.mark.django_db


def cost(client: Client, path: str) -> int:
    with CaptureQueriesContext(connection) as made:
        assert client.get(path).status_code == 200
    return len(made)


def flat(client: Client, path: str, add: Callable[[], Any]) -> None:
    add()
    one = cost(client, path)
    for _ in range(3):
        add()
    assert cost(client, path) == one


@pytest.fixture
def signed(client: Client, grace: Any) -> Client:
    client.force_login(grace)
    return client


def test_the_skeleton_list(signed: Client, grace: Any) -> None:
    def add() -> None:
        SkeletonImport.objects.create(
            owner=grace,
            source_kind="openstax",
            source_url=f"https://openstax.org/{uuid.uuid4()}",
            source_version="1",
            licence="CC BY",
            outline="1. Cells",
            job=lifecycle.start("skeleton", by=grace),
        )

    flat(signed, "/api/studio/skeletons", add)


def test_the_request_queue(signed: Client) -> None:
    def add() -> None:
        request_grouping.schedule(_made(f"Topic {uuid.uuid4()}", "Explain it."))

    flat(signed, "/api/studio/requests", add)


def test_a_drafts_proposals(signed: Client, ada: Any) -> None:
    rebuild_index(SALMON, commit="budgets")
    draft: Draft = drafts.open_existing("salmon", by=ada)
    base = drafts.latest(draft)

    def add() -> None:
        DraftProposal.objects.create(
            draft=draft,
            base_revision=base,
            request_id=uuid.uuid4(),
            job=lifecycle.start("ai-drafting", by=ada),
        )

    flat(signed, f"/api/studio/drafts/{draft.public_id}/ai/proposals", add)


def test_the_drafts_list(signed: Client, ada: Any) -> None:
    """Each draft's latest revision, contributors and landing, asked once for all (part 10, A4)."""
    rebuild_index(SALMON, commit="budgets")
    ids = iter(["tpm", "salmon", "gene-expression", "dna-and-genes"])

    def add() -> None:
        drafts.open_existing(next(ids), by=ada)

    flat(signed, "/api/studio/drafts", add)


def approved_draft(node_id: str, by: Any) -> Draft:
    from logged import record

    from code_api.drafts.services import DraftEvent

    draft = drafts.open_existing(node_id, by=by)
    Draft.objects.filter(pk=draft.pk).update(state=Draft.State.APPROVED)
    record(draft, DraftEvent.Kind.APPROVED, by=by, revision=1, reason="r", self_approved=True)
    return Draft.objects.get(pk=draft.pk)


def test_the_drafts_ready_to_land(client: Client, otto: Any) -> None:
    """Each approved draft's revisions, node, links and approval, asked once for all."""
    rebuild_index(SALMON, commit="budgets")
    client.force_login(otto)
    ids = iter(["tpm", "salmon", "gene-expression", "dna-and-genes"])
    flat(client, "/api/studio/landings/ready", lambda: approved_draft(next(ids), otto))


def test_the_landings_list(
    client: Client, otto: Any, settings: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each landing's entries, their drafts and whether it landed, asked once for all."""
    from code_api.landing import services as landing

    monkeypatch.setattr("code_api.landing._batch.land.delay", lambda public_id: None)
    settings.CODE_GITHUB_APP = APP
    rebuild_index(SALMON, commit="budgets")
    client.force_login(otto)
    ids = iter(["tpm", "salmon", "gene-expression", "dna-and-genes"])
    flat(
        client,
        "/api/studio/landings",
        lambda: landing.start([approved_draft(next(ids), otto)], by=otto),
    )


def test_the_review_queue(client: Client, ada: Any, grace: Any) -> None:
    """Each submitted draft's look, submission, review, verdicts and scores, asked once for all."""
    from logged import record

    from code_api.drafts.services import DraftEvent

    rebuild_index(SALMON, commit="budgets")
    client.force_login(grace)
    ids = iter(["tpm", "salmon", "gene-expression", "dna-and-genes"])

    def add() -> None:
        draft = drafts.open_existing(next(ids), by=ada)
        Draft.objects.filter(pk=draft.pk).update(state=Draft.State.SUBMITTED)
        record(draft, DraftEvent.Kind.SUBMITTED, by=ada, revision=1)

    flat(client, "/api/studio/review", add)
