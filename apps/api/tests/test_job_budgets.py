"""A list of runs costs the same queries for one row as for many (part 9's final review): a
subject's word comes from its job, so every list fetches the job with its rows."""

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from places import SALMON

from code_api.content.index import rebuild_index
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft
from code_api.jobs import lifecycle
from code_api.studio import request_grouping, requests
from code_api.studio.models import DraftProposal, SkeletonImport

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
        request_grouping.schedule(requests.create(f"Topic {uuid.uuid4()}", "Explain it."))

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
