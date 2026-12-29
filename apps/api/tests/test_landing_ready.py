"""The drafts ready to land (M4.9c spec, M4LS.1). Needs Compose's Postgres."""

from functools import reduce
from typing import Any

import pytest
from changed import NOTHING, Changed
from django.test import Client
from fake_github import FakeGitHub
from logged import fresh, record
from places import SALMON

from code_api.accounts.models import User
from code_api.content.index import rebuild_index
from code_api.content.models import Region
from code_api.drafts import services as drafts
from code_api.drafts.services import Draft, DraftEvent
from code_api.landing import services as github
from code_api.landing import services as landing
from code_api.landing.services import Landing
from code_schema import Level, TextBlock
from code_schema.edits import DeleteExamQuestion, SetFields, UpdateBlock
from code_schema.node import NodeFields

pytestmark = pytest.mark.django_db

READY = "/api/studio/landings/ready"


@pytest.fixture(autouse=True)
def _indexed(settings: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    rebuild_index(SALMON, commit="base-1")
    settings.CODE_GITHUB_APP = object()
    monkeypatch.setattr("code_api.landing._batch.land.delay", lambda public_id: None)


def approve(draft: Draft, judge: User) -> Draft:
    number = drafts.latest(draft).number
    Draft.objects.filter(pk=draft.pk).update(state=Draft.State.APPROVED)
    by = draft.created_by
    record(draft, DraftEvent.Kind.APPROVED, by=judge, revision=number, self_approved=by == judge)
    return Draft.objects.get(pk=draft.pk)


def edited(node_id: str, edit: Any, author: User) -> Draft:
    draft = drafts.open_existing(node_id, by=author)
    drafts.save(draft, based_on=1, edit=Changed(edit), by=author)
    return draft


def listed(by: User) -> dict[str, dict[str, Any]]:
    client = Client()
    client.force_login(by)
    answer = client.get(READY)
    assert answer.status_code == 200, answer.content
    return {row["node_id"]: row for row in answer.json()}


def test_approved_drafts_no_landing_holds_in_node_order(ada: User, grace: User, otto: User) -> None:
    tpm = approve(edited("tpm", lambda n: SetFields(minutes=n.minutes + 1).run(n), ada), grace)
    salmon = approve(
        edited("salmon", lambda n: SetFields(minutes=n.minutes + 1).run(n), ada), grace
    )
    drafts.open_existing("k-mers", by=ada)  # open: not ready
    landing.start(fresh(salmon), by=otto)  # held: not ready
    rows = listed(otto)
    assert list(rows) == ["tpm"]
    row = rows["tpm"]
    assert (row["public_id"], row["revision"], row["folder"]) == (
        str(tpm.public_id),
        2,
        "transcriptomics/tpm",
    )
    assert row["region"] == Region.objects.get(id="transcriptomics").name
    assert (row["approved_by"]["name"], row["self_approved"]) == (grace.name, False)


def test_files_say_what_changes_and_leave_out_the_rest(ada: User, grace: User, otto: User) -> None:
    approve(edited("tpm", lambda n: SetFields(minutes=n.minutes + 1).run(n), ada), grace)
    body = TextBlock(markdown="Shorter.\n")
    approve(edited("salmon", lambda n: UpdateBlock(at=0, block=body).run(n), ada), grace)
    rows = listed(otto)
    assert rows["tpm"]["files"] == [{"file": "node", "change": "changed"}]
    assert rows["salmon"]["files"] == [{"file": "body", "change": "changed"}]


def test_an_exam_emptied_is_removed(ada: User, grace: User, otto: User) -> None:
    def empty(n: Any) -> Any:
        return reduce(lambda m, q: DeleteExamQuestion(question_id=q.id).run(m), n.exam, n)

    approve(edited("tpm", empty, ada), grace)
    # The stem that placed TPM's table went with its question, and so did the table (M6FG.5).
    assert listed(otto)["tpm"]["files"] == [
        {"file": "exam", "change": "removed"},
        {"file": "figures/two-transcripts.yaml", "change": "removed"},
    ]


def test_a_new_node_is_new_throughout(otto: User) -> None:
    draft = drafts.open_new(
        "bubbles",
        NodeFields(
            title="Bubbles",
            claim="A claim.",
            region="algorithms",
            level=Level.INTRODUCTORY,
            minutes=10,
        ),
        by=otto,
    )
    approve(draft, otto)
    row = listed(otto)["bubbles"]
    assert {"file": "node", "change": "new"} in row["files"]
    assert {each["change"] for each in row["files"]} == {"new"}
    assert row["self_approved"] is True


def test_only_an_operator_reads_it(grace: User) -> None:
    client = Client()
    client.force_login(grace)
    answer = client.get(READY)
    assert (answer.status_code, answer.json()["code"]) == (403, "CA0102")


def test_a_landing_id_still_reads_as_one(otto: User) -> None:
    # Review Focus 2: /ready is not a landing id, and an unknown id is still CA0310.
    client = Client()
    client.force_login(otto)
    answer = client.get("/api/studio/landings/00000000-0000-0000-0000-000000000000")
    assert (answer.status_code, answer.json()["code"]) == (404, "CA0310")


def land(client: Client, *ids: object) -> dict[str, Any]:
    answer = client.post(
        "/api/studio/landings", {"drafts": [str(i) for i in ids]}, content_type="application/json"
    )
    assert answer.status_code == 202, answer.content
    body: dict[str, Any] = answer.json()
    return body


def test_a_landing_from_ready_to_landed(ada: User, grace: User, otto: User) -> None:
    # Done when (M4LS.4): two drafts land, one is dropped with its reason, the rest reach the index.
    tpm = approve(edited("tpm", lambda n: SetFields(minutes=n.minutes + 1).run(n), ada), grace)
    salmon = approve(
        edited("salmon", lambda n: SetFields(minutes=n.minutes + 1).run(n), ada), grace
    )
    client = Client()
    client.force_login(otto)
    assert set(listed(otto)) == {"tpm", "salmon"}
    started = land(client, tpm.public_id, salmon.public_id)
    assert (started["state"], started["landed"]) == ("pending", False)
    assert listed(otto) == {}

    fake = FakeGitHub(since={"base-1": {"transcriptomics/tpm/body.md"}})
    made = landing.run(Landing.objects.get(public_id=started["public_id"]), fake)
    read = client.get(f"/api/studio/landings/{made.public_id}").json()
    assert read["state"] == "open"
    dropped = next(e for e in read["entries"] if e["node_id"] == "tpm")
    assert (dropped["live"], dropped["dropped_code"]) == (False, "CA0306")
    assert set(listed(otto)) == {"tpm"}  # dropped, still approved, ready again

    fake.merged.add(made.pull_number or 0)
    landing.watch(made, fake)
    read = client.get(f"/api/studio/landings/{made.public_id}").json()
    assert (read["state"], read["landed"]) == ("merged", False)

    landing.mark_landed("index-2", lambda ancestor, commit: True)
    read = client.get(f"/api/studio/landings/{made.public_id}").json()
    assert (read["state"], read["landed"]) == ("merged", True)
    assert set(listed(otto)) == {"tpm"}


@pytest.mark.django_db(transaction=True)
def test_two_callers_at_once_mark_a_landing_once(
    ada: User, grace: User, otto: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    # #589: caller A has moved the drafts and not yet committed when caller B reads the landing.
    import threading
    import time
    from contextlib import contextmanager

    from django.db import connection

    salmon = approve(
        edited("salmon", lambda n: SetFields(minutes=n.minutes + 1).run(n), ada), grace
    )
    client = Client()
    client.force_login(otto)
    fake = FakeGitHub()
    started = land(client, salmon.public_id)
    made = landing.run(Landing.objects.get(public_id=started["public_id"]), fake)
    fake.merged.add(made.pull_number or 0)
    landing.watch(made, fake)

    moved = threading.Event()
    original = drafts.moving_all

    @contextmanager
    def held_open(chosen: Any, *names: str) -> Any:
        with original(chosen, *names) as moves:
            yield moves
        if threading.current_thread().name == "A":
            moved.set()
            time.sleep(1)  # A's transaction stays open while B reads

    monkeypatch.setattr(drafts, "moving_all", held_open)
    answers: dict[str, object] = {}

    def caller(name: str) -> None:
        try:
            answers[name] = landing.mark_landed("index-2", lambda a, c: True)
        except Exception as error:
            answers[name] = error
        finally:
            connection.close()

    a = threading.Thread(target=caller, args=("A",), name="A")
    a.start()
    assert moved.wait(10)
    b = threading.Thread(target=caller, args=("B",), name="B")
    b.start()
    a.join(20)
    b.join(20)
    assert answers == {"A": 1, "B": 0}
    assert DraftEvent.objects.filter(draft=salmon, kind="landed").count() == 1


def test_a_closed_landing_gives_its_drafts_back(
    ada: User, grace: User, otto: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeGitHub()
    monkeypatch.setattr(github, "from_settings", lambda: fake)
    salmon = approve(
        edited("salmon", lambda n: SetFields(minutes=n.minutes + 1).run(n), ada), grace
    )
    client = Client()
    client.force_login(otto)
    made = landing.run(
        Landing.objects.get(public_id=land(client, salmon.public_id)["public_id"]), fake
    )
    fake.checks[made.pull_number or 0] = (("validate", "https://ci.test/1"),)
    landing.watch(made, fake)
    assert listed(otto) == {}  # a failed landing holds its drafts
    answer = client.post(f"/api/studio/landings/{made.public_id}/close")
    assert (answer.status_code, answer.json()["landed"]) == (200, False)
    assert set(listed(otto)) == {"salmon"}


def test_a_landing_whose_drafts_were_all_dropped_is_refused_and_gives_them_back(
    ada: User, grace: User, otto: User
) -> None:
    # Review Focus 1.
    tpm = approve(edited("tpm", lambda n: SetFields(minutes=n.minutes + 1).run(n), ada), grace)
    client = Client()
    client.force_login(otto)
    started = land(client, tpm.public_id)
    fake = FakeGitHub(since={"base-1": {"transcriptomics/tpm/body.md"}})
    landing.run(Landing.objects.get(public_id=started["public_id"]), fake)
    read = client.get(f"/api/studio/landings/{started['public_id']}").json()
    assert (read["state"], read["landed"]) == ("refused", False)
    assert read["reason"]
    assert set(listed(otto)) == {"tpm"}


def test_a_ready_row_names_the_drafts_it_needs(otto: User) -> None:
    from code_schema import Link
    from code_schema.edits import SetLinks

    def opened(node_id: str) -> Draft:
        return drafts.open_new(
            node_id,
            NodeFields(
                title=node_id.capitalize(),
                claim=f"The claim of {node_id}.",
                region="transcriptomics",
                level=Level.FOUNDATIONS,
                minutes=10,
            ),
            by=otto,
        )

    base, tied = opened("base"), opened("tied")
    ties = [Link(node="base", reason="It leans on base."), Link(node="tpm", reason="Indexed.")]
    drafts.save(
        tied,
        based_on=1,
        edit=SetLinks(link_kind="needs", links=tuple(ties)),
        by=otto,
    )
    approve(base, otto)
    approve(tied, otto)
    rows = {row.draft.node_id: row.needs for row in landing.ready()}
    assert rows == {"base": [], "tied": ["base"]}
    listed = Client()
    listed.force_login(otto)
    assert {row["node_id"]: row["needs"] for row in listed.get(READY).json()} == rows


def test_an_image_only_change_is_listed(ada: User, otto: User) -> None:
    # #358: replacing an image's file names it among the changed files.
    rebuild_index(SALMON)
    draft = drafts.open_existing("de-bruijn-graphs", by=ada)
    path = SALMON / "algorithms" / "de-bruijn-graphs" / "images" / "kmers-in-a-row.png"
    redrawn = path.read_bytes() + b"\x00"
    drafts.save(
        draft,
        based_on=1,
        edit=NOTHING,
        by=ada,
        images={"kmers-in-a-row.png": redrawn},
    )
    approve(draft, otto)
    [row] = [r for r in landing.ready() if r.draft.node_id == "de-bruijn-graphs"]
    assert row.files == [("images/kmers-in-a-row.png", "changed")]


def test_ready_costs_the_same_for_one_draft_as_for_two(ada: User, grace: User) -> None:
    """Part 10 spec, A4, kept by part 5: each draft's first revision is read with the rest, not
    one at a time (the review found one more query a draft)."""
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    def counted() -> int:
        with CaptureQueriesContext(connection) as made:
            assert landing.ready()
        return len(made.captured_queries)

    approve(edited("tpm", lambda n: SetFields(minutes=n.minutes + 1).run(n), ada), grace)
    one = counted()
    approve(edited("salmon", lambda n: SetFields(minutes=n.minutes + 1).run(n), ada), grace)
    assert counted() == one
