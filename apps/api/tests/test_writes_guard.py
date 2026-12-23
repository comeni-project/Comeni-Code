"""The run-time write guard sees a write from the wrong app (watched failing, part 10 spec, A6)."""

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
    assert wrong_writer(delete, [DRAFTS, ".../django/db/models/deletion.py"], OWNERS) is None
    assert wrong_writer(delete, [".../apps/api/tests/test_review.py"], OWNERS) is None


def test_a_fake_a_test_hands_an_app_writes_as_the_test() -> None:
    sql = 'UPDATE "drafts_draft" SET "state" = %s'
    fake = ".../apps/api/tests/test_review.py"
    assert wrong_writer(sql, [fake, REVIEW, fake], OWNERS) is None
