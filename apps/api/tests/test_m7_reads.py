"""M7's reads are bounded, take a fixed number of queries, and never write (#509)."""

import uuid
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from places import SALMON
from runs import ran, stored

from code_api.content import live
from code_api.content.index import rebuild_index
from code_api.jobs.models import Job
from code_api.requests import services as requests
from code_api.requests.services import ContentRequest, RequestSubmission
from code_api.tracks import _connecting as connecting
from code_api.tracks import services as tracks
from code_api.tracks.models import NamedTrack, RouteBundle


def _made(title: str, description: str, **kwargs: object) -> ContentRequest:  # noqa: D103
    from code_api.requests.services import open_request

    return open_request(title, description, **kwargs)[0]  # type: ignore[arg-type]


pytestmark = pytest.mark.django_db


def asked(title: str, times: int, goals: list[str] | None = None) -> ContentRequest:
    item = _made(title, "Explain it.")
    for _ in range(times):
        RequestSubmission.objects.create(
            request=item,
            idempotency_key=uuid.uuid4(),
            title=title,
            description="Again.",
            route_goals=goals or [],
        )
    return item


def queries(client: Client, url: str) -> int:
    with CaptureQueriesContext(connection) as seen:
        assert client.get(url).status_code == 200
    return len(seen)


def test_the_request_queue_takes_the_same_queries_for_more_rows(client: Client, ada: Any) -> None:
    client.force_login(ada)
    for at in range(3):
        item = asked(f"Topic {at}", 2, ["salmon"])
        requests.decide(
            item.public_id,
            "snooze",
            expected_version=1,
            by=ada,
            reason="Later.",
            until=timezone.now() + timedelta(days=1),
        )
    few = queries(client, "/api/studio/requests")
    for at in range(3, 15):
        item = asked(f"Topic {at}", 2, ["salmon"])
        requests.decide(
            item.public_id,
            "snooze",
            expected_version=1,
            by=ada,
            reason="Later.",
            until=timezone.now() + timedelta(days=1),
        )
    assert queries(client, "/api/studio/requests") == few


def test_a_staff_read_writes_no_grouping_state(client: Client, ada: Any) -> None:

    item = asked("Topic", 0)
    # Part 9 spec, J4: a grouping past its job's deadline reads unavailable, writing nothing.
    assert item.grouping_job_id is not None
    ran(item.grouping_job_id, Job.State.RUNNING, stuck=True)
    client.force_login(ada)
    (row,) = client.get("/api/studio/requests").json()
    assert row["grouping_state"] == "unavailable"
    assert stored(item.grouping_job_id) == "running"


def test_a_stuck_grouping_can_be_asked_again(
    client: Client,
    ada: Any,
    django_capture_on_commit_callbacks: Callable[..., Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from code_api.requests import _grouping as request_grouping

    sent: list[str] = []
    monkeypatch.setattr(request_grouping, "enqueue", sent.append)
    item = asked("Topic", 0)
    assert item.grouping_job_id is not None
    stuck = item.grouping_job_id
    ran(stuck, Job.State.RUNNING, stuck=True)
    client.force_login(ada)
    with django_capture_on_commit_callbacks(execute=True):
        answer = client.post(f"/api/studio/requests/{item.public_id}/grouping")
    assert answer.json()["grouping_state"] == "pending" and str(item.public_id) in sent
    item.refresh_from_db()
    assert item.grouping_job_id != stuck and item.grouping_job is not None
    assert item.grouping_job.attempt == 2


def accepted(title: str, times: int, ada: Any, goals: list[str] | None = None) -> None:
    item = asked(title, times, goals)
    requests.decide(item.public_id, "accept", expected_version=1, by=ada)


def test_the_implementing_queue_is_paged_ranked_and_takes_fixed_queries(
    client: Client, ada: Any
) -> None:
    client.force_login(ada)
    accepted("Blocks two routes", 2, ada, ["salmon"])
    item = ContentRequest.objects.get(title="Blocks two routes")
    RequestSubmission.objects.create(
        request=item,
        idempotency_key=uuid.uuid4(),
        title="x",
        description="y",
        route_goals=["dna-and-genes"],
    )
    accepted("Asked three times", 3, ada)
    accepted("Asked once", 1, ada)
    few = queries(client, "/api/studio/implementing")
    titles = [row["title"] for row in client.get("/api/studio/implementing").json()]
    assert titles == ["Blocks two routes", "Asked three times", "Asked once"]
    for at in range(100):
        accepted(f"Topic {at}", 0, ada)
    assert queries(client, "/api/studio/implementing") == few
    first = client.get("/api/studio/implementing").json()
    rest = client.get("/api/studio/implementing?offset=100").json()
    assert len(first) == 100 and len(rest) == 3


def test_the_track_catalogue_loads_the_index_once(
    client: Client, grace: Any, otto: Any, settings: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings.CODE_AI_MODEL = None
    settings.CODE_AI_API_KEY = None
    rebuild_index(SALMON)
    monkeypatch.setattr(connecting, "enqueue", lambda identity: None)
    for goal in ["dna-and-genes", "gene-expression"]:
        bundle = connecting.request([goal])
        ran(bundle.job_id, Job.State.REFUSED)
        bundle.refresh_from_db()
        for item in bundle.connecting_texts.all():
            edited = tracks.review_text(
                bundle.public_id,
                item.key,
                item.version,
                "edit",
                by=grace,
                text="Connect the permitted claims to this learning goal.",
            )
            tracks.review_text(bundle.public_id, item.key, edited.version, "approve", by=otto)
        tracks.publish(bundle.public_id, goal, by=grace)
    # As a model-written bundle reads: its word from its job, not by hand.
    for bundle in RouteBundle.objects.all():
        ran(bundle.job_id, Job.State.SUCCEEDED)
    RouteBundle.objects.update(by_hand=False)
    loads: list[int] = []
    real = live._read

    def counted() -> Any:
        loads.append(1)
        return real()

    live.forget()
    monkeypatch.setattr(live, "_read", counted)
    assert NamedTrack.objects.count() == 2
    with CaptureQueriesContext(connection) as made:
        assert len(client.get("/api/explore").json()["tracks"]) == 2
    assert len(loads) == 1
    client.force_login(grace)
    with CaptureQueriesContext(connection) as staffed:
        assert len(client.get("/api/studio/tracks").json()) == 2
    assert len(loads) == 1  # the build is read once, whatever asks
    # A bundle's word is its job's: fetched with the bundle, never one query per track (part 9).
    alone = [q for q in [*made, *staffed] if q["sql"].startswith('SELECT "jobs_job"')]
    assert alone == []


def test_asking_again_cancels_a_grouping_still_queued(
    client: Client, ada: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#583: the old job is not left queued to go stuck."""
    from code_api.requests import _grouping as request_grouping

    monkeypatch.setattr(request_grouping, "enqueue", lambda identity: None)
    item = asked("Topic", 0)
    first = item.grouping_job_id
    assert first is not None
    client.force_login(ada)
    client.post(f"/api/studio/requests/{item.public_id}/grouping")
    assert stored(first) == "cancelled"
