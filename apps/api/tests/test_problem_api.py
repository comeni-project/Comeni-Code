"""A draft's problem (M6.7 spec, M6PR.6): saved whole through its own edit, re-read byte for byte,
its block never deleted alone, one review key, landed beside the node's other files. Needs
Compose's Postgres."""

from types import SimpleNamespace
from typing import Any

import pytest
from django.test import Client
from places import SALMON

from code_api.accounts.models import User
from code_api.content import live
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft
from code_api.landing import _batch
from code_api.review._keys import review_keys

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("indexed")]

FOLDER = SALMON / "algorithms" / "de-bruijn-graphs"
PROBLEM = (FOLDER / "problem.yaml").read_text()


@pytest.fixture
def client(ada: User) -> Client:
    client = Client()
    client.force_login(ada)
    return client


def opened(ada: User) -> str:
    return str(drafts.open_existing("de-bruijn-graphs", by=ada).public_id)


def at(client: Client, draft: str) -> dict[str, Any]:
    body: dict[str, Any] = client.get(f"/api/studio/drafts/{draft}").json()
    return body


def test_a_draft_starts_with_its_problem_and_sends_it(client: Client, ada: User) -> None:
    draft = opened(ada)
    node = at(client, draft)["node"]
    assert node["problem"]["text"] == PROBLEM
    assert node["problem"]["sample_dataset"].startswith("3\n")
    assert {"kind": "problem"} in node["blocks"]
    assert node["problem"]["rationale"].startswith("Each read adds the edges")
    assert node["problem"]["mistakes"] == [
        {"name": "duplicates", "callout": "Every edge appears once"}
    ]


def test_a_problem_is_saved_whole_and_reads_back(client: Client, ada: User) -> None:
    draft = opened(ada)
    changed = PROBLEM.replace("Construct a de Bruijn graph", "Build a de Bruijn graph")
    saved = client.post(
        f"/api/studio/drafts/{draft}/edits",
        {"revision": 1, "edit": {"kind": "set-problem", "text": changed}},
        content_type="application/json",
    )
    assert saved.status_code == 200, saved.content
    node = at(client, draft)["node"]
    assert node["problem"]["text"] == changed
    revision = drafts.latest(Draft.objects.get(public_id=draft))
    assert revision.texts["problem.yaml"] == changed


def test_a_failing_problem_is_refused_with_its_codes(client: Client, ada: User) -> None:
    draft = opened(ada)
    refused = client.post(
        f"/api/studio/drafts/{draft}/edits",
        {
            "revision": 1,
            "edit": {
                "kind": "set-problem",
                "text": PROBLEM.replace("kit: de-bruijn-edges", "kit: walk"),
            },
        },
        content_type="application/json",
    )
    assert refused.status_code == 422
    assert refused.json()["code"] == "CA0208"
    assert [p["code"] for p in refused.json()["problems"]] == ["CS1106"]
    assert refused.json()["problems"][0]["field"] == "kit"
    assert refused.json()["detail"] == "The problem would not validate."


def test_a_problem_is_removed_with_its_block(client: Client, ada: User) -> None:
    draft = opened(ada)
    gone = client.post(
        f"/api/studio/drafts/{draft}/edits",
        {"revision": 1, "edit": {"kind": "remove-problem"}},
        content_type="application/json",
    )
    assert gone.status_code == 200, gone.content
    node = at(client, draft)["node"]
    assert node["problem"] is None
    assert {"kind": "problem"} not in node["blocks"]


def test_the_problem_block_is_not_deleted_through_blocks(client: Client, ada: User) -> None:
    """Review Focus 5: CA0205, the file kept; a move keeps it too."""
    draft = opened(ada)
    blocks = at(client, draft)["node"]["blocks"]
    place = blocks.index({"kind": "problem"})
    refused = client.post(
        f"/api/studio/drafts/{draft}/edits",
        {"revision": 1, "edit": {"kind": "delete-block", "at": place}},
        content_type="application/json",
    )
    assert refused.status_code == 422 and refused.json()["code"] == "CA0205"
    moved = client.post(
        f"/api/studio/drafts/{draft}/edits",
        {"revision": 1, "edit": {"kind": "move-block", "at": place, "to": 0}},
        content_type="application/json",
    )
    assert moved.status_code == 200, moved.content
    node = at(client, draft)["node"]
    assert node["blocks"][0] == {"kind": "problem"} and node["problem"]["text"] == PROBLEM


def test_review_keys_the_problem_once(ada: User) -> None:
    draft = Draft.objects.get(public_id=opened(ada))
    node, _ = drafts.node_of(draft)
    assert node is not None
    keys = [key.key for key in review_keys(node)]
    assert keys.count("problem") == 1
    place = next(i for i, block in enumerate(node.blocks) if type(block).__name__ == "ProblemBlock")
    assert f"block/{place}" not in keys


def test_a_landing_carries_the_problem_and_its_removal(client: Client, ada: User) -> None:
    draft_id = opened(ada)
    draft = Draft.objects.get(public_id=draft_id)
    folder = draft.opened_in
    changed = PROBLEM.replace("Construct", "Build")
    client.post(
        f"/api/studio/drafts/{draft_id}/edits",
        {"revision": 1, "edit": {"kind": "set-problem", "text": changed}},
        content_type="application/json",
    )
    entry = SimpleNamespace(draft=draft, revision=2)
    files = _batch._files(entry, live.current())  # type: ignore[arg-type]  # noqa: SLF001
    assert files[f"{folder}/problem.yaml"] == changed
    client.post(
        f"/api/studio/drafts/{draft_id}/edits",
        {"revision": 2, "edit": {"kind": "remove-problem"}},
        content_type="application/json",
    )
    entry = SimpleNamespace(draft=draft, revision=3)
    files = _batch._files(entry, live.current())  # type: ignore[arg-type]  # noqa: SLF001
    assert files[f"{folder}/problem.yaml"] is None


def test_problem_versions_are_kept_in_a_bounded_cache() -> None:
    """#594: one version per problem text and kit, in a bounded cache."""
    from code_api.content import problems

    info = problems._version.cache_info()  # noqa: SLF001
    assert info.maxsize is not None and info.maxsize <= 1024
