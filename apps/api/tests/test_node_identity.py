"""A node renamed and moved stays the same to everything that names it (self-hosting part 3)."""

import re
import shutil
from importlib import import_module
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from changed import Changed
from django.apps import apps
from django.test import Client
from fake_github import FakeGitHub
from logged import fresh, record
from places import SALMON
from runs import ran

from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.content import live
from code_api.content.index import rebuild_index
from code_api.drafts import services as drafts
from code_api.drafts.services import AlreadyANode, Draft, DraftEvent
from code_api.jobs.models import Job
from code_api.landing import services as landing
from code_api.landing.services import Landing
from code_api.requests import services as requests
from code_api.requests.models import ContentRequest, RequestSubmission
from code_api.tracks import _connecting as connecting
from code_api.tracks import services as tracks
from code_schema.edits import SetFields
from code_schema.node import NodeFields

pytestmark = pytest.mark.django_db

NAMES = "renamed:\n  tpm: [transcripts-per-million]\nremoved: [old-topic]\n"
ROUTE = "/api/routes?goal=salmon"


@pytest.fixture
def renamed(tmp_path: Path) -> Path:
    """The Salmon fixtures, with tpm renamed and moved to another folder, and nothing else."""
    root = shutil.copytree(SALMON, tmp_path / "content")
    (root / "transcriptomics" / "tpm").rename(root / "statistics" / "transcripts-per-million")
    (root / "names.yaml").write_text(NAMES, encoding="utf-8")
    return root


def approved(node_id: str, by: User) -> Draft:
    """Edited and approved, begun from the live index."""
    draft = drafts.open_existing(node_id, by=by)
    edit = Changed(lambda n: SetFields(minutes=n.minutes + 1).run(n))
    drafts.save(draft, based_on=1, edit=edit, by=by)
    Draft.objects.filter(pk=draft.pk).update(state=Draft.State.APPROVED)
    record(draft, DraftEvent.Kind.APPROVED, by=by, revision=2, reason="r", self_approved=True)
    return fresh(draft)[0]


def test_its_page_its_neighbours_and_every_route_are_as_they_were(
    client: Client, renamed: Path
) -> None:
    rebuild_index(SALMON)
    page, route = client.get("/api/nodes/tpm").json(), client.get(ROUTE).json()
    build = rebuild_index(renamed)
    assert build.problems == []
    after = client.get("/api/nodes/tpm").json()
    assert after.pop("folder") == "statistics/transcripts-per-million"
    assert after == {key: value for key, value in page.items() if key != "folder"}
    assert client.get(ROUTE).json() == route


def test_what_was_stored_about_it_still_names_it(
    client: Client, renamed: Path, settings: Any, grace: User
) -> None:
    """What a learner knows (their log names nodes by id), a track that teaches it, and a request
    that became it."""
    lin = User.objects.create_user("lin@example.org", role=Role.REVIEWER)
    settings.CODE_AI_MODEL = settings.CODE_AI_API_KEY = None
    rebuild_index(SALMON)
    bundle = connecting.request(["tpm"])
    ran(bundle.job_id, Job.State.REFUSED)
    bundle.refresh_from_db()
    for text in bundle.connecting_texts.all():
        words = "Connect the permitted claims to this learning goal."
        now = tracks.review_text(
            bundle, text.key, "edit", expected=text.version, by=lin, text=words
        )
        tracks.review_text(bundle, text.key, "approve", expected=now.version, by=grace)
    bundle.refresh_from_db()
    tracks.publish(bundle, "Counting transcripts", by=grace)
    wish, _ = requests.open_request("Transcripts per million", "What does it mean?")
    ContentRequest.objects.filter(pk=wish.pk).update(state="merged", merged_node_id="tpm")
    receipt = RequestSubmission.objects.create(
        request=wish, title=wish.title, idempotency_key=uuid4()
    )

    asked = [f"{ROUTE}&known=tpm", "/api/explore", "/api/routes?goal=tpm"]
    asked.append(f"/api/requests/{receipt.public_id}")
    before = [client.get(url) for url in asked]
    assert [answer.status_code for answer in before] == [200] * len(asked)
    assert "Counting transcripts" in before[1].content.decode()
    assert rebuild_index(renamed).problems == []
    for url, answer in zip(asked, before, strict=True):
        assert client.get(url).json() == answer.json(), url


def test_its_page_answers_to_its_new_name_with_its_id(client: Client, renamed: Path) -> None:
    rebuild_index(renamed)
    assert client.get("/api/nodes/transcripts-per-million").json()["id"] == "tpm"


def test_search_reads_its_new_name(client: Client, renamed: Path) -> None:
    rebuild_index(renamed)
    found = client.get("/api/search?q=transcripts-per-million").json()["results"]
    assert found[0]["id"] == "tpm"


def test_a_removed_node_is_said_to_be_removed(client: Client, renamed: Path) -> None:
    rebuild_index(renamed)
    gone, never = client.get("/api/nodes/old-topic"), client.get("/api/nodes/never")
    assert (gone.status_code, gone.json()["detail"]) == (404, "'old-topic' was removed.")
    assert (never.status_code, never.json()["detail"]) == (404, "No topic with id 'never'.")


@pytest.mark.parametrize("name", ["tpm", "transcripts-per-million", "old-topic"])
def test_no_draft_opens_as_a_new_node_with_a_taken_name(
    renamed: Path, otto: User, name: str
) -> None:
    rebuild_index(renamed)
    fields = live.current().nodes["salmon"]
    with pytest.raises(AlreadyANode):
        drafts.open_new(name, fields, by=otto)


def test_a_draft_keeps_its_nodes_digest_and_shows_its_folder_now(
    renamed: Path, otto: User, client: Client
) -> None:
    rebuild_index(SALMON)
    draft = drafts.open_existing("tpm", by=otto)
    assert draft.base_digest == live.current().digests["tpm"]
    client.force_login(otto)
    url = f"/api/studio/drafts/{draft.public_id}"
    assert client.get(url).json()["folder"] == "transcriptomics/tpm"
    rebuild_index(renamed)
    assert draft.base_digest == live.current().digests["tpm"]
    assert client.get(url).json()["folder"] == "statistics/transcripts-per-million"


def test_a_draft_open_through_the_upgrade_gets_its_nodes_digest(otto: User) -> None:
    """Drafts kept the whole build's digest before; one with an image, so its bytes count."""
    rebuild_index(SALMON)
    draft = approved("de-bruijn-graphs", otto)
    Draft.objects.filter(pk=draft.pk).update(base_digest="the build's")
    import_module("code_api.drafts.migrations.0003_node_digest").from_the_first_revision(apps, None)
    assert fresh(draft)[0].base_digest == live.current().digests["de-bruijn-graphs"]


# ── Landing (I6) ────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def waiting(settings: Any, monkeypatch: pytest.MonkeyPatch, otto: User) -> Landing:
    """tpm's draft approved and its landing asked for, begun before main moved on."""
    settings.CODE_GITHUB_APP = object()
    monkeypatch.setattr("code_api.landing._batch.land.delay", lambda public_id: None)
    rebuild_index(SALMON, commit="base-1")
    return landing.start([approved("tpm", otto)], by=otto)


def dropped(made: Landing) -> tuple[str, str]:
    entry = made.batch_entries.get()
    return entry.dropped_code, entry.dropped_reason


def test_a_draft_open_through_a_rename_lands_in_the_new_folder(
    waiting: Landing, renamed: Path
) -> None:
    fake = FakeGitHub(trees={"main-0": renamed})
    made = landing.run(waiting, fake)
    assert (made.state, dropped(made)) == ("open", ("", ""))
    parent, files, _ = fake.commits["commit-1"]
    assert parent == "main-0"
    assert "statistics/transcripts-per-million/node.yaml" in files
    assert {path.rsplit("/transcripts-per-million/")[0] for path in files} == {"statistics"}


def test_a_node_renamed_and_changed_is_still_left_out(waiting: Landing, renamed: Path) -> None:
    body = "statistics/transcripts-per-million/body.md"
    made = landing.run(waiting, FakeGitHub(trees={"main-0": renamed}, changed={body}))
    assert made.state == "refused"
    assert dropped(made) == ("CA0306", "tpm changed on main since this draft was opened.")


def test_a_node_removed_since_is_left_out_and_said_so(
    waiting: Landing, tmp_path: Path, client: Client, otto: User
) -> None:
    root = shutil.copytree(SALMON, tmp_path / "content")
    shutil.rmtree(root / "transcriptomics" / "tpm")
    (root / "names.yaml").write_text("removed: [tpm]\n", encoding="utf-8")
    for path in root.rglob("node.yaml"):  # whatever linked to it no longer does
        text = path.read_text(encoding="utf-8")
        path.write_text(re.sub(r"  - node: tpm\n(    .*\n)+", "", text), encoding="utf-8")
    made = landing.run(waiting, FakeGitHub(trees={"main-0": root}))
    assert dropped(made) == ("CA0306", "tpm was removed from main since this draft was opened.")
    # Its draft is still read, at the folder it was opened in.
    client.force_login(otto)
    draft = Draft.objects.get()
    seen = client.get(f"/api/studio/drafts/{draft.public_id}").json()
    assert seen["folder"] == "transcriptomics/tpm"


def test_a_main_that_cannot_be_read_refuses_the_landing_and_keeps_its_drafts(
    waiting: Landing, tmp_path: Path
) -> None:
    broken = shutil.copytree(SALMON, tmp_path / "broken")
    (broken / "regions.yaml").unlink()
    fake = FakeGitHub(trees={"main-0": broken})
    made = landing.run(waiting, fake)
    assert made.state == "refused" and fake.commits == {} and fake.branches == {}
    assert "main cannot be read" in made.reason and "regions.yaml lists 0" in made.reason
    assert Draft.objects.get().state == "approved"
    assert not made.batch_entries.filter(live=True).exists()


def test_a_main_that_moves_while_it_is_read_is_read_again(
    waiting: Landing, renamed: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeGitHub(trees={"main-0": SALMON, "main-1": renamed})

    looks = iter(["main-0"])  # the landing's look; the follower's, just after, finds main-1
    fake.main = "main-1"
    monkeypatch.setattr(fake, "head", lambda: next(looks, "main-1"))
    made = landing.run(waiting, fake)
    assert (made.state, made.main_head, fake.commits["commit-1"][0]) == ("open", "main-1", "main-1")
    assert "statistics/transcripts-per-million/node.yaml" in fake.commits["commit-1"][1]


def test_a_new_node_whose_name_was_taken_since_is_left_out(
    settings: Any, monkeypatch: pytest.MonkeyPatch, otto: User, renamed: Path
) -> None:
    settings.CODE_GITHUB_APP = object()
    monkeypatch.setattr("code_api.landing._batch.land.delay", lambda public_id: None)
    rebuild_index(SALMON, commit="base-1")
    salmon = live.current().nodes["salmon"]
    fields = NodeFields(
        title="TPM", claim="A claim.", region=salmon.region, level=salmon.level, minutes=5
    )
    draft = drafts.open_new("transcripts-per-million", fields, by=otto)
    Draft.objects.filter(pk=draft.pk).update(state=Draft.State.APPROVED)
    record(draft, DraftEvent.Kind.APPROVED, by=otto, revision=1, reason="r", self_approved=True)
    made = landing.start(fresh(draft), by=otto)
    assert dropped(landing.run(made, FakeGitHub(trees={"main-0": renamed})))[0] == "CA0307"
