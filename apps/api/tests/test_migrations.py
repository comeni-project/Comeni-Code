"""Migrations carry an existing index forward (M4.1.2 final review)."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from code_api.studio.models import Revision
from code_schema.provenance import write_provenance

BODY = "Lead.\n\n{% try kmers-per-read %}\n\nAfter.\n"


@pytest.mark.django_db(transaction=True)
def test_rows_indexed_before_blocks_get_their_blocks() -> None:
    executor = MigrationExecutor(connection)
    before = [("content", "0003_resource_video")]
    executor.migrate(before)
    old = executor.loader.project_state(before).apps
    region = old.get_model("content", "Region").objects.create(
        id="algorithms", name="Algorithms", position=0
    )
    old.get_model("content", "Node").objects.create(
        id="de-bruijn-graphs",
        title="de Bruijn graphs",
        claim="A claim.",
        region=region,
        level="intermediate",
        minutes=17,
        body=BODY,
        folder="algorithms/de-bruijn-graphs",
    )
    after = [("content", "0004_node_blocks")]
    executor = MigrationExecutor(connection)
    executor.migrate(after)
    new = executor.loader.project_state(after).apps
    assert new.get_model("content", "Node").objects.get(id="de-bruijn-graphs").blocks == [
        {"kind": "text", "markdown": "Lead.\n\n"},
        {"kind": "try", "question": "kmers-per-read"},
        {"kind": "text", "markdown": "\nAfter.\n"},
    ]
    executor.loader.build_graph()
    executor.migrate(executor.loader.graph.leaf_nodes())


@pytest.mark.django_db(transaction=True)
def test_the_index_keeps_no_body_column() -> None:
    # M4.1.3 (spec M4R.4): blocks are the body in the index; the raw body was written, never read.
    with connection.cursor() as cursor:
        columns = connection.introspection.get_table_description(cursor, "content_node")
    assert "body" not in [column.name for column in columns]


@pytest.mark.django_db(transaction=True)
def test_answers_keep_their_values_as_text() -> None:
    # M4.4 (spec M4W.2, #173): answers and tolerances become text, their values kept.
    executor = MigrationExecutor(connection)
    before = [("content", "0006_exam_question")]
    executor.migrate(before)
    old = executor.loader.project_state(before).apps
    region = old.get_model("content", "Region").objects.create(id="r", name="R", position=0)
    node = old.get_model("content", "Node").objects.create(
        id="n",
        title="N",
        claim="A claim.",
        region=region,
        level="intermediate",
        minutes=5,
        folder="r/n",
    )
    old.get_model("content", "Question").objects.create(
        node=node,
        position=0,
        question_id="q",
        kind="number",
        ask="How many?",
        answer=96.0,
        tolerance=0.5,
        rationale="Because.",
    )
    after = [("content", "0007_read_model")]
    executor = MigrationExecutor(connection)
    executor.migrate(after)
    new = executor.loader.project_state(after).apps
    question = new.get_model("content", "Question").objects.get(question_id="q")
    assert (question.answer, question.tolerance) == ("96", "0.5")
    executor.loader.build_graph()
    executor.migrate(executor.loader.graph.leaf_nodes())


@pytest.mark.django_db(transaction=True)
def test_drafts_opened_before_the_log_get_their_opened_event() -> None:
    executor = MigrationExecutor(connection)
    before = [("accounts", "0003_invite"), ("studio", "0001_initial")]
    executor.migrate(before)
    old = executor.loader.project_state(before).apps
    user = old.get_model("accounts", "User").objects.create(email="ada@example.org", role="author")
    draft = old.get_model("studio", "Draft").objects.create(
        node_id="tpm", folder="transcriptomics/tpm", created_by_id=user.pk
    )
    revision = old.get_model("studio", "Revision").objects.create(
        draft=draft, number=1, node_yaml="", saved_by_id=user.pk, change="opened from the index"
    )
    gone = old.get_model("studio", "Draft").objects.create(
        node_id="salmon", folder="quantification/salmon", state="discarded"
    )
    for number in (1, 2):
        old.get_model("studio", "Revision").objects.create(
            draft=gone, number=number, node_yaml="", saved_by_id=user.pk, change="a save"
        )
    after = [("accounts", "0003_invite"), ("studio", "0002_review")]
    executor = MigrationExecutor(connection)
    executor.migrate(after)
    new = executor.loader.project_state(after).apps
    (event,) = new.get_model("studio", "DraftEvent").objects.filter(draft_id=draft.pk)
    assert (event.kind, event.by_id, event.at, event.revision) == (
        "opened",
        user.pk,
        revision.saved_at,
        1,
    )
    # #188: a draft discarded before the log replays as discarded, at its last revision.
    gone_events = new.get_model("studio", "DraftEvent").objects.filter(draft_id=gone.pk)
    assert [(e.kind, e.by_id, e.revision) for e in gone_events.order_by("id")] == [
        ("opened", user.pk, 1),
        ("discarded", None, 2),
    ]
    executor.loader.build_graph()
    executor.migrate(executor.loader.graph.leaf_nodes())


@pytest.mark.django_db(transaction=True)
def test_going_back_before_review_reopens_drafts_under_review() -> None:
    # #188: M4.4 knows only open and discarded.
    executor = MigrationExecutor(connection)
    review = [("accounts", "0003_invite"), ("studio", "0002_review")]
    executor.migrate(review)
    new = executor.loader.project_state(review).apps
    draft = new.get_model("studio", "Draft").objects.create(
        node_id="tpm", folder="transcriptomics/tpm", state="submitted"
    )
    before = [("accounts", "0003_invite"), ("studio", "0001_initial")]
    executor = MigrationExecutor(connection)
    executor.migrate(before)
    old = executor.loader.project_state(before).apps
    assert old.get_model("studio", "Draft").objects.get(pk=draft.pk).state == "open"
    executor.loader.build_graph()
    executor.migrate(executor.loader.graph.leaf_nodes())


@pytest.mark.django_db(transaction=True)
def test_request_keys_become_v2_and_live_collisions_keep_the_earliest() -> None:
    from code_api.studio import titles

    executor = MigrationExecutor(connection)
    before = [("studio", "0020_route_text_origin_and_retry")]
    executor.migrate(before)
    old = executor.loader.project_state(before).apps.get_model("studio", "ContentRequest")
    for title, key, state in [
        ("Why don't reads map?", "a" * 64, "requested"),
        ("why dont reads map", "b" * 64, "accepted"),
        ("WHY DON'T READS MAP", "c" * 64, "declined"),
        ("Café", "d" * 64, "requested"),
    ]:
        old.objects.create(title=title, description="Asked.", grouping_key=key, state=state)
    old.objects.create(title="From a skeleton", description="Mapped.", grouping_key=None)
    after = [("studio", "0021_request_title_key_v2")]
    executor = MigrationExecutor(connection)
    executor.migrate(after)
    new = executor.loader.project_state(after).apps.get_model("studio", "ContentRequest")
    keys = dict(new.objects.values_list("title", "grouping_key"))
    shared = titles.key("why dont reads map")
    assert keys["Why don't reads map?"] == shared and keys["WHY DON'T READS MAP"] == shared
    assert keys["why dont reads map"] is None and keys["From a skeleton"] is None
    assert keys["Café"] == titles.key("cafe")
    executor.loader.build_graph()
    executor.migrate(executor.loader.graph.leaf_nodes())


@pytest.mark.django_db(transaction=True)
def test_a_revisions_files_become_one_map() -> None:
    executor = MigrationExecutor(connection)
    before = [("studio", "0021_request_title_key_v2")]
    executor.migrate(before)
    old = executor.loader.project_state(before).apps
    draft = old.get_model("studio", "Draft").objects.create(node_id="tpm", folder="t/tpm")
    held = {"version": 1, "receipts": {}, "items": {}}
    kept = old.get_model("studio", "Revision").objects.create(
        draft=draft,
        number=1,
        node_yaml="title: TPM\n",
        body_md="Prose.\n",
        exam_yaml="exam: []\n",
        figures={"flow.yaml": "component: flow\n"},
        provenance=held,
        change="a save",
    )
    executor = MigrationExecutor(connection)
    executor.migrate(executor.loader.graph.leaf_nodes())
    revision = Revision.objects.get(pk=kept.pk)
    assert dict(revision.texts) == {
        "node.yaml": "title: TPM\n",
        "body.md": "Prose.\n",
        "exam.yaml": "exam: []\n",
        "figures/flow.yaml": "component: flow\n",
        "provenance.json": write_provenance(held),
    }
    assert revision.provenance == held
