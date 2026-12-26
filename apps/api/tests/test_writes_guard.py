"""The run-time write guard sees a write from the wrong app (watched failing, part 10 spec, A6)."""

from typing import Any

import pytest
from writes import wrong_writer

OWNERS = {"drafts_draft": "drafts", "review_review": "review"}
REVIEW = ".../src/code_api/review/_steps.py"
DRAFTS = ".../src/code_api/drafts/_moves.py"


def test_a_write_to_another_apps_table_is_caught() -> None:
    sql = 'UPDATE "drafts_draft" SET "state" = %s WHERE "drafts_draft"."id" = %s'
    assert wrong_writer(sql, [REVIEW], OWNERS) == f"review wrote drafts's table: {sql}"


def test_the_innermost_app_is_the_writer() -> None:
    sql = 'UPDATE "drafts_draft" SET "state" = %s'
    assert wrong_writer(sql, [REVIEW, DRAFTS], OWNERS) is None


def test_a_row_lock_is_a_write() -> None:
    sql = 'SELECT "drafts_draft"."id" FROM "drafts_draft" FOR UPDATE OF "drafts_draft"'
    assert wrong_writer(sql, [REVIEW], OWNERS) is not None


def test_reads_cascades_and_tests_are_not_its() -> None:
    read = 'SELECT "drafts_draft"."id" FROM "drafts_draft"'
    assert wrong_writer(read, [REVIEW], OWNERS) is None
    delete = 'DELETE FROM "review_review" WHERE "id" IN (%s)'
    collector = ".../django/db/models/deletion.py"
    # A cascade: drafts deleted its own row, and the database's keys took review's with it.
    assert wrong_writer(delete, [DRAFTS, collector], OWNERS, origin="drafts_draft") is None
    assert wrong_writer(delete, [".../apps/api/tests/test_review.py"], OWNERS) is None


def test_a_fake_a_test_hands_an_app_writes_as_the_test() -> None:
    sql = 'UPDATE "drafts_draft" SET "state" = %s'
    fake = ".../apps/api/tests/test_review.py"
    assert wrong_writer(sql, [fake, REVIEW, fake], OWNERS) is None


def test_a_delete_is_judged_by_the_table_it_was_asked_of() -> None:
    """The final review: every ORM delete runs through the collector, so a delete of another app's
    rows is that app's write, even though the collector makes it."""
    delete = 'DELETE FROM "review_review" WHERE "id" IN (%s)'
    collector = ".../django/db/models/deletion.py"
    said = wrong_writer(delete, [DRAFTS, collector], OWNERS, origin="review_review")
    assert said is not None and said.startswith("drafts wrote review's table")


@pytest.mark.django_db
@pytest.mark.plants_a_foreign_write
@pytest.mark.usefixtures("indexed")
def test_a_real_delete_of_another_apps_rows_is_caught(ada: Any) -> None:
    """Watched failing on a real ORM delete, made from code that says it is drafts'."""
    from django.db import connection
    from writes import Guard

    from code_api.drafts import services as drafts
    from code_api.review.models import Review

    draft = drafts.open_existing("tpm", by=ada)
    event = drafts.events(draft, "opened")[0]
    Review.objects.create(draft=draft, submission=event, number=1, reviewer=ada)
    planted = compile(
        "Review.objects.filter(draft=draft).delete()",
        "/repo/apps/api/src/code_api/drafts/_planted.py",
        "exec",
    )
    guard = Guard()
    with connection.execute_wrapper(guard):
        exec(planted, {"Review": Review, "draft": draft})  # noqa: S102
    assert any(said.startswith("drafts wrote review's table") for said in guard.found)


def test_a_plain_row_lock_is_a_write_to_every_table_it_locks() -> None:
    """#589: `select_for_update()` with no `of=` locks every table the query names."""
    alone = 'SELECT "drafts_draft"."id" FROM "drafts_draft" WHERE "id" = %s FOR UPDATE'
    assert wrong_writer(alone, [REVIEW], OWNERS) is not None
    joined = (
        'SELECT "review_review"."id" FROM "review_review" INNER JOIN "drafts_draft" '
        'ON ("review_review"."draft_id" = "drafts_draft"."id") FOR UPDATE'
    )
    said = wrong_writer(joined, [REVIEW], OWNERS)
    assert said is not None and said.startswith("review wrote drafts's table")


@pytest.mark.django_db(transaction=True)
@pytest.mark.plants_a_foreign_write
@pytest.mark.usefixtures("indexed")
def test_a_write_in_another_thread_is_caught(ada: Any) -> None:
    """#589: a thread's connection is guarded as the test's is."""
    import threading

    from django.db import connection
    from writes import guarding

    from code_api.drafts import services as drafts
    from code_api.drafts.services import Draft

    draft = drafts.open_existing("tpm", by=ada)
    planted = compile(
        "Draft.objects.filter(pk=pk).update(node_id='tpm')",
        "/repo/apps/api/src/code_api/review/_planted.py",
        "exec",
    )

    def write() -> None:
        try:
            exec(planted, {"Draft": Draft, "pk": draft.pk})  # noqa: S102
        finally:
            connection.close()

    with guarding() as guard:
        thread = threading.Thread(target=write)
        thread.start()
        thread.join(10)
    assert any(said.startswith("review wrote drafts's table") for said in guard.found), guard.found


@pytest.mark.django_db(transaction=True)
def test_guarding_leaves_no_guard_behind() -> None:
    """#590's review: a connection reopened while guarded held the guard twice, and kept one."""
    from django.db import connection
    from writes import guarding

    from code_api.accounts.models import User

    connection.close()
    with guarding() as guard:
        list(User.objects.all())  # reopens the connection
        assert connection.execute_wrappers.count(guard) == 1
    assert guard not in connection.execute_wrappers
