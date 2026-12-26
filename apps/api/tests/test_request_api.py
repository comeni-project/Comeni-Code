"""Anonymous receipts reveal disposition; staff triage is atomic and gated."""

import json
import uuid
from typing import Any

import pytest
import work
from django.test import Client

from code_api.requests.services import ContentRequest, RequestDecision


def _made(title: str, description: str, **kwargs: object) -> ContentRequest:  # noqa: D103
    from code_api.requests.services import open_request

    return open_request(title, description, **kwargs)[0]  # type: ignore[arg-type]


pytestmark = pytest.mark.django_db


def post(client: Client, url: str, body: Any) -> Any:
    return client.post(url, data=json.dumps(body), content_type="application/json")


def test_intake_replay_groups_demand_and_keeps_receipts_private(client: Client) -> None:
    body = {"request_id": str(uuid.uuid4()), "title": "DNA", "description": "Explain pairing."}
    first = post(client, "/api/requests", body)
    assert first.status_code == 200
    assert post(client, "/api/requests", body).json() == first.json()
    second = post(
        client, "/api/requests", {**body, "request_id": str(uuid.uuid4()), "title": "dna"}
    )
    assert ContentRequest.objects.count() == 1
    assert ContentRequest.objects.get().submissions.count() == 2
    assert second.json()["receipt"] != first.json()["receipt"]
    assert set(first.json()) == {"receipt", "title", "state", "reason", "node_id"}
    item = ContentRequest.objects.get()
    missing = client.get(f"/api/requests/{item.public_id}")
    assert missing.status_code == 404 and missing.json()["code"] == "CA0600"


def test_anonymous_cannot_read_staff_queue_or_decide(client: Client) -> None:
    assert client.get("/api/studio/requests").status_code == 401
    assert post(client, "/api/studio/requests/decisions", {"decisions": []}).status_code == 401


def test_bulk_stale_decision_rolls_back_the_whole_batch(client: Client, ada: Any) -> None:
    first = _made("DNA", "Pairing.")
    second = _made("RNA", "Transcription.")
    client.force_login(ada)
    response = post(
        client,
        "/api/studio/requests/decisions",
        {
            "decisions": [
                {"identity": str(first.public_id), "version": 1, "action": "accept"},
                {"identity": str(second.public_id), "version": 2, "action": "accept"},
            ]
        },
    )
    assert response.status_code == 409 and response.json()["code"] == "CA0600"
    first.refresh_from_db()
    assert first.state == "requested" and RequestDecision.objects.count() == 0


def test_only_a_merge_reads_its_target(client: Client, ada: Any) -> None:
    # #590's review: a decline naming a target nobody has is a decline; the target is a merge's.
    item = _made("DNA", "Pairing.")
    client.force_login(ada)
    decision = {"identity": str(item.public_id), "version": 1, "action": "decline"}
    response = post(
        client,
        "/api/studio/requests/decisions",
        {"decisions": [{**decision, "reason": "Covered.", "target_request": str(uuid.uuid4())}]},
    )
    assert response.status_code == 200, response.content
    item.refresh_from_db()
    assert item.state == "declined"


def test_receipt_shows_decline_reason_but_not_actor(client: Client, ada: Any) -> None:
    made = post(
        client,
        "/api/requests",
        {
            "request_id": str(uuid.uuid4()),
            "title": "DNA",
            "description": "Pairing.",
        },
    ).json()
    item = ContentRequest.objects.get()
    work.decide(item.public_id, "decline", expected_version=1, by=ada, reason="Covered already.")
    answer = client.get(f"/api/requests/{made['receipt']}").json()
    assert answer["reason"] == "Covered already." and "actor" not in answer


def test_intake_is_bounded(client: Client) -> None:
    for at in range(21):
        response = post(
            client,
            "/api/requests",
            {
                "request_id": str(uuid.uuid4()),
                "title": f"DNA {at}",
                "description": "Pairing.",
            },
        )
    assert response.status_code == 429 and response.json()["code"] == "CA0601"


def intake(client: Client, title: str, forwarded: str = "") -> Any:
    return client.post(
        "/api/requests",
        data=json.dumps(
            {"request_id": str(uuid.uuid4()), "title": title, "description": "Pairing."}
        ),
        content_type="application/json",
        headers={"X-Forwarded-For": forwarded} if forwarded else None,
    )


def test_the_intake_bound_is_per_person_behind_the_proxy(client: Client) -> None:
    # nginx appends the address it saw, so the last entry is the one to trust.
    for at in range(20):
        assert intake(client, f"DNA {at}", forwarded="198.51.100.7").status_code == 200
    assert intake(client, "DNA 20", forwarded="198.51.100.7").status_code == 429
    forged = intake(client, "DNA 21", forwarded="198.51.100.8, 198.51.100.7")
    assert forged.status_code == 429
    assert intake(client, "DNA 22", forwarded="198.51.100.8").status_code == 200


def test_route_text_does_not_spend_the_request_bound(client: Client) -> None:
    for _ in range(25):
        client.post(
            "/api/routes/text",
            data=json.dumps({"goals": ["no-such-node"]}),
            content_type="application/json",
        )
    assert intake(client, "DNA").status_code == 200


def test_a_region_set_after_a_decline_leaves_the_receipt_reason(client: Client, ada: Any) -> None:
    from code_api.content.models import Region

    region = Region.objects.create(id="genomics", name="Genomics", position=1)
    receipt = intake(client, "DNA").json()["receipt"]
    item = ContentRequest.objects.get()
    work.decide(item.public_id, "decline", expected_version=1, by=ada, reason="Covered already.")
    work.set_region(item.public_id, 2, region.id, by=ada)
    assert client.get(f"/api/requests/{receipt}").json()["reason"] == "Covered already."


def test_titles_group_by_the_v2_key(client: Client) -> None:
    for title in ["Why don't my reads map?", "why dont my  reads map", "WHY DON’T MY READS MAP"]:
        assert intake(client, title).status_code == 200
    intake(client, "Café basics")
    intake(client, "cafe basics")
    intake(client, "reads to genes")
    intake(client, "genes to reads")
    asked = {item.title: item.submissions.count() for item in ContentRequest.objects.all()}
    assert asked == {
        "Why don't my reads map?": 3,
        "Café basics": 2,
        "reads to genes": 1,
        "genes to reads": 1,
    }


def test_a_new_ask_after_a_decline_opens_a_fresh_request_linked_to_it(
    client: Client, ada: Any
) -> None:
    first = intake(client, "DNA").json()["receipt"]
    declined = ContentRequest.objects.get()
    work.decide(
        declined.public_id, "decline", expected_version=1, by=ada, reason="Covered already."
    )
    later = intake(client, "dna").json()
    assert later["state"] == "requested" and later["reason"] == ""
    assert client.get(f"/api/requests/{first}").json()["state"] == "declined"
    fresh = ContentRequest.objects.exclude(pk=declined.pk).get()
    assert fresh.earlier_id == declined.pk and fresh.submissions.count() == 1
    assert intake(client, "DNA").json()["state"] == "requested"
    assert fresh.submissions.count() == 2
    client.force_login(ada)
    row = next(
        row
        for row in client.get("/api/studio/requests?state=requested").json()
        if row["public_id"] == str(fresh.public_id)
    )
    assert row["earlier"] == {
        "public_id": str(declined.public_id),
        "state": "declined",
        "reason": "Covered already.",
    }
