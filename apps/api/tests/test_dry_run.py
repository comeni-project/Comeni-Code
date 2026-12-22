"""A dry run checks an edit as its save would, and stores nothing (part 8 spec, K5).

The composer and the problem tab send the edit they would save, with `dry_run`, as an author pauses;
the answer says whether the save would go through, with the save's own problems, and the figure as
far as it reads. Needs Compose's Postgres.
"""

from typing import Any

import pytest
from django.test import Client

from code_api.accounts.models import User
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("indexed")]

FLOW = (
    "component: flow\n"
    "alt: Reads become k-mers.\n"
    "data:\n"
    "  nodes:\n"
    "    - {id: reads, label: reads}\n"
    "    - {id: kmers, label: k-mers}\n"
    "  edges:\n"
    "    - {from: reads, to: kmers}\n"
)


@pytest.fixture
def client(ada: User) -> Client:
    client = Client()
    client.force_login(ada)
    return client


def opened(client: Client, node: str = "de-bruijn-graphs") -> str:
    answer = client.post("/api/studio/drafts", {"node_id": node}, content_type="application/json")
    assert answer.status_code == 201, answer.content
    return str(answer.json()["public_id"])


def dry(client: Client, draft: str, edit: dict[str, Any], revision: int = 1) -> Any:
    body = {"revision": revision, "edit": edit, "dry_run": True}
    return client.post(f"/api/studio/drafts/{draft}/edits", body, content_type="application/json")


def stored(draft: str) -> int:
    return drafts.latest(Draft.objects.get(public_id=draft)).number


def test_a_figure_that_would_save_says_so_and_stores_nothing(client: Client) -> None:
    draft = opened(client)
    answer = dry(client, draft, {"kind": "add-figure", "at": 0, "caption": "Steps.", "text": FLOW})
    assert answer.status_code == 200, answer.content
    body = answer.json()
    assert body["saves"] is True and body["problems"] == []
    assert body["figure"]["component"] == "flow" and "derived" in body["figure"]
    assert stored(draft) == 1


def test_a_figure_with_no_alt_text_yet_is_still_drawn(client: Client) -> None:
    draft = opened(client)
    text = FLOW.replace("alt: Reads become k-mers.\n", "")
    body = dry(client, draft, {"kind": "add-figure", "at": 0, "caption": "", "text": text}).json()
    assert body["saves"] is False
    assert [(p["code"], p["field"]) for p in body["problems"]] == [("CS1024", "alt")]
    assert body["figure"]["component"] == "flow"


def test_a_file_that_does_not_parse_is_its_problem_not_a_500(client: Client) -> None:
    draft = opened(client)
    answer = dry(client, draft, {"kind": "add-figure", "at": 0, "caption": "", "text": "a: [\n"})
    assert answer.status_code == 200, answer.content
    body = answer.json()
    assert body["saves"] is False and body["figure"] is None
    assert [p["code"] for p in body["problems"]] == ["CS1023"]


def test_a_stale_dry_run_is_ca0203(client: Client) -> None:
    answer = dry(client, opened(client), {"kind": "set-fields", "minutes": 9}, revision=7)
    assert (answer.status_code, answer.json()["code"]) == (409, "CA0203")


def test_a_problem_dry_run_answers_its_sample(client: Client) -> None:
    draft = opened(client)
    node, _ = drafts.node_of(Draft.objects.get(public_id=draft))
    assert node is not None and node.problem is not None
    body = dry(client, draft, {"kind": "set-problem", "text": node.problem.text}).json()
    assert body["saves"] is True and body["problem"]["sample_output"]
    assert stored(draft) == 1


def test_the_figure_kits_are_served(client: Client) -> None:
    kits = client.get("/api/studio/figure-kits").json()
    assert len(kits) == 9
    graph = next(kit for kit in kits if kit["name"] == "kmer-graph")
    assert graph["data_schema"]["type"] == "object" and graph["starter"]["k"] == 3
    assert "kmers" in graph["derived"] and [task["name"] for task in graph["tasks"]] == ["trace"]
    assert Client().get("/api/studio/figure-kits").status_code == 401


def test_a_new_figure_with_no_caption_yet_is_still_drawn(client: Client) -> None:
    """The final review's finding: alt text written before the caption. The block's empty caption
    would not read back (CA0210), which a save refuses; a dry run says so and still draws."""
    draft = opened(client)
    answer = dry(client, draft, {"kind": "add-figure", "at": 0, "caption": "", "text": FLOW})
    assert answer.status_code == 200, answer.content
    body = answer.json()
    assert body["saves"] is False and [p["code"] for p in body["problems"]] == ["CA0210"]
    assert body["figure"]["component"] == "flow"
    assert stored(draft) == 1


def test_an_edit_that_cannot_apply_is_a_problem_of_the_check(client: Client) -> None:
    answer = dry(client, opened(client), {"kind": "delete-block", "at": 99})
    assert answer.status_code == 200, answer.content
    assert [p["code"] for p in answer.json()["problems"]] == ["CA0205"]
