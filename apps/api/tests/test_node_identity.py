"""A node renamed and moved stays the same to everything that names it (self-hosting part 3)."""

import re
import shutil
from importlib import import_module
from itertools import count
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from changed import NOTHING, Changed
from django.apps import apps
from django.test import Client
from fake_github import FakeGitHub
from github_stub import APP
from logged import fresh, record
from places import SALMON
from runs import ran

from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.content import live
from code_api.content.index import rebuild_index
from code_api.content.models import IndexBuild, Node
from code_api.content.reads import NotBuilt
from code_api.drafts import services as drafts
from code_api.drafts.services import AlreadyANode, Draft, DraftEvent, NotIndexed
from code_api.jobs.models import Job
from code_api.landing import services as landing
from code_api.landing.services import Landing
from code_api.requests import services as requests
from code_api.requests.models import ContentRequest, RequestSubmission
from code_api.tracks import _connecting as connecting
from code_api.tracks import services as tracks
from code_schema import Link
from code_schema.edits import SetFields, SetLinks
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


@pytest.mark.parametrize("path", ["routes?goal=NAME", "nodes/NAME/exam", "nodes/NAME/images/x.png"])
def test_what_answers_only_to_the_id_says_which_it_is(
    client: Client, renamed: Path, path: str
) -> None:
    rebuild_index(renamed)
    answer = client.get(f"/api/{path.replace('NAME', 'transcripts-per-million')}")
    said = "'transcripts-per-million' is a later name of 'tpm'."
    assert (answer.status_code, answer.json()["detail"]) == (404, said)


def test_a_draft_opened_by_a_later_name_is_the_nodes(renamed: Path, otto: User) -> None:
    rebuild_index(renamed)
    assert drafts.open_existing("transcripts-per-million", by=otto).node_id == "tpm"
    with pytest.raises(NotIndexed, match="old-topic was removed"):
        drafts.open_existing("old-topic", by=otto)


def test_no_draft_opens_from_an_index_of_an_earlier_format(otto: User) -> None:
    """Its rows have no digests, so the draft would be taken for a new node's."""
    rebuild_index(SALMON)
    IndexBuild.objects.update(format="earlier")
    Node.objects.update(digest="")
    live.forget()
    with pytest.raises(NotBuilt):
        drafts.open_existing("tpm", by=otto)
    assert not Draft.objects.exists()


def test_studio_says_which_id_a_link_to_a_later_name_means(renamed: Path, otto: User) -> None:
    rebuild_index(renamed)
    draft = drafts.open_existing("k-mers", by=otto)
    link = Link(node="transcripts-per-million", reason="Counts come next.")
    drafts.save(draft, based_on=1, edit=SetLinks(link_kind="goes-deeper", links=(link,)), by=otto)
    said = [p.message for p in drafts.Look(draft).problems if p.code == "CS0501"]
    assert said == ["transcripts-per-million is a later name of tpm — a link names the id, `tpm`"]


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
    settings.CODE_GITHUB_APP = APP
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
    root = without_tpm(shutil.copytree(SALMON, tmp_path / "content"))
    made = landing.run(waiting, FakeGitHub(trees={"main-0": root}))
    assert dropped(made) == ("CA0306", "tpm was removed from main since this draft was opened.")
    # Its draft is still read, at the folder it was opened in.
    client.force_login(otto)
    draft = Draft.objects.get()
    seen = client.get(f"/api/studio/drafts/{draft.public_id}").json()
    assert seen["folder"] == "transcriptomics/tpm"


def without_tpm(root: Path) -> Path:
    shutil.rmtree(root / "transcriptomics" / "tpm")
    (root / "names.yaml").write_text("removed: [tpm]\n", encoding="utf-8")
    for path in root.rglob("node.yaml"):  # whatever linked to it no longer does
        text = path.read_text(encoding="utf-8")
        path.write_text(re.sub(r"  - node: tpm\n(    .*\n)+", "", text), encoding="utf-8")
    return root


def test_a_draft_of_a_removed_node_is_no_node_to_link_to(tmp_path: Path, otto: User) -> None:
    """It can never land, so a link to it is a missing node's, not a draft's still to come."""
    rebuild_index(SALMON)
    drafts.open_existing("tpm", by=otto)
    draft = drafts.open_existing("salmon", by=otto)  # it needs tpm
    rebuild_index(without_tpm(shutil.copytree(SALMON, tmp_path / "content")))
    codes = {p.code for p in drafts.Look(draft).problems if p.message.startswith("tpm")}
    assert codes == {"CS0501"} and "tpm" not in drafts.live_nodes()


def test_files_of_every_kind_land_where_each_node_is_now(
    waiting: Landing, renamed: Path, otto: User
) -> None:
    """Two drafts, both nodes moved since: an image replaced, one left alone."""
    waiting.batch_entries.all().delete()
    Landing.objects.all().delete()
    graphs = approved("de-bruijn-graphs", otto)
    name = "kmers-in-a-row.png"
    redrawn = (SALMON / "algorithms/de-bruijn-graphs/images" / name).read_bytes() + b"\x00"
    Draft.objects.filter(pk=graphs.pk).update(state=Draft.State.OPEN)
    drafts.save(fresh(graphs)[0], based_on=2, edit=NOTHING, by=otto, images={name: redrawn})
    Draft.objects.filter(pk=graphs.pk).update(state=Draft.State.APPROVED)
    record(graphs, DraftEvent.Kind.APPROVED, by=otto, revision=3, reason="r", self_approved=True)
    (renamed / "algorithms" / "de-bruijn-graphs").rename(renamed / "statistics" / "word-graphs")
    (renamed / "names.yaml").write_text(
        NAMES.replace("renamed:\n", "renamed:\n  de-bruijn-graphs: [word-graphs]\n")
    )
    tpm = Draft.objects.get(node_id="tpm")
    fake = FakeGitHub(trees={"main-0": renamed})
    made = landing.run(landing.start(fresh(graphs, tpm), by=otto), fake)
    assert made.state == "open", made.reason
    files = fake.commits["commit-1"][1]
    assert files[f"statistics/word-graphs/images/{name}"] == redrawn
    assert {"/".join(path.split("/")[:2]) for path in files} == {
        "statistics/word-graphs",
        "statistics/transcripts-per-million",
    }


def test_a_main_that_cannot_be_fetched_refuses_the_landing(waiting: Landing) -> None:
    fake = FakeGitHub(fail_with="GitHub answered 502: Bad Gateway.", fail_on="tarball")
    made = landing.run(waiting, fake)
    assert (made.state, made.reason) == ("refused", "GitHub answered 502: Bad Gateway.")
    assert not made.batch_entries.filter(live=True).exists()


def test_a_main_that_never_stands_still_says_so(
    waiting: Landing, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake, looks = FakeGitHub(), count()
    monkeypatch.setattr(fake, "head", lambda: f"main-{next(looks)}")
    made = landing.run(waiting, fake)
    said = "main kept moving while it was read. Land again."
    assert (made.state, made.reason) == ("refused", said)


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
    settings.CODE_GITHUB_APP = APP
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
