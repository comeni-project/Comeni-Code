"""Rows from before part 9 read the same word after its migrations (part 9, J6; Review Focus 5).

The migrations are run backwards to the tables as they were, a row is written in every old state,
and the migrations run forwards again: each subject now has a job and reads as it did."""

from datetime import timedelta
from typing import Any

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

pytestmark = pytest.mark.django_db(transaction=True)

Target = tuple[str, str | None]
BEFORE: list[Target] = [("studio", "0001_initial"), ("ai", "0001_initial"), ("jobs", None)]


def migrate(targets: list[Target]) -> Any:
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(targets)
    after = MigrationExecutor(connection)
    named = [(app, name) for app, name in targets if name is not None]
    return after.loader.project_state(named).apps


def latest() -> list[Target]:
    leaves: list[Target] = list(MigrationExecutor(connection).loader.graph.leaf_nodes())
    return leaves


def test_old_rows_read_the_same_word_after_the_migrations() -> None:
    old = migrate(BEFORE)
    User = old.get_model("accounts", "User")
    owner = User.objects.create(
        email="ada@example.org", public_id="6f1c2d3e-0000-4000-8000-000000000001"
    )
    now = timezone.now()
    Import = old.get_model("studio", "SkeletonImport")
    for state in ("queued", "running", "ready", "refused", "failed"):
        Import.objects.create(
            owner=owner,
            source_kind="openstax",
            source_url=f"https://openstax.org/{state}",
            source_version="1",
            licence="CC BY 4.0",
            outline="1. Cells",
            state=state,
            code="CA0603" if state in ("refused", "failed") else "",
            created_at=now,
        )
    Bundle = old.get_model("studio", "RouteBundle")
    for at, state in enumerate(("queued", "ready", "refused")):
        Bundle.objects.create(fingerprint=f"f{at}", snapshot={}, state=state, queued_at=now)
    Request = old.get_model("studio", "ContentRequest")
    for at, state in enumerate(("pending", "running", "ready", "unavailable")):
        Request.objects.create(
            title=f"Topic {at}", description="Explain.", grouping_state=state, created_at=now
        )
    # A stuck run before part 9 read as failed from its age: so it does after, from its deadline.
    Import.objects.create(
        owner=owner,
        source_kind="openstax",
        source_url="https://openstax.org/stuck",
        source_version="1",
        licence="CC BY 4.0",
        outline="1. Cells",
        state="running",
        started_at=now - timedelta(minutes=7),
        created_at=now - timedelta(minutes=7),
    )

    migrate(latest())
    from code_api.studio.models import ContentRequest, RouteBundle, SkeletonImport

    words = {made.source_url.rsplit("/", 1)[1]: made.state for made in SkeletonImport.objects.all()}
    assert words == {
        "queued": "queued",
        "running": "running",
        "ready": "ready",
        "refused": "refused",
        "failed": "failed",
        "stuck": "failed",
    }
    assert SkeletonImport.objects.get(source_url__endswith="refused").code == "CA0603"
    assert sorted(bundle.state for bundle in RouteBundle.objects.all()) == [
        "queued",
        "ready",
        "refused",
    ]
    assert [item.grouping_state for item in ContentRequest.objects.order_by("pk")] == [
        "pending",
        "running",
        "ready",
        "unavailable",
    ]
