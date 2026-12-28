"""A draft's `Look` reads its latest revision alone, and who saved it from a small query: never
every revision whole (the second audit: bytes grew with saves times the node's size)."""

from typing import Any

import pytest

from code_api.accounts.models import User
from code_api.drafts import services as drafts
from code_api.drafts.models import Revision
from code_schema.edits import SetFields

pytestmark = pytest.mark.django_db


@pytest.fixture
def loaded(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """The numbers of every revision read whole from the database."""
    seen: list[int] = []
    made = Revision.from_db.__func__  # type: ignore[attr-defined]

    def counted(cls: type[Revision], /, db: Any, names: Any, values: Any, **rest: Any) -> Revision:
        revision: Revision = made(cls, db, names, values, **rest)
        if "texts" in names:
            seen.append(revision.number)
        return revision

    monkeypatch.setattr(Revision, "from_db", classmethod(counted))
    return seen


def _saved(by: User, times: int) -> drafts.Draft:
    draft = drafts.open_existing("tpm", by=by)
    for at in range(times):
        drafts.save(draft, based_on=at + 1, edit=SetFields(minutes=10 + at), by=by)
    return draft


def test_a_look_reads_only_its_latest_revision(
    indexed: None, ada: User, grace: User, loaded: list[int]
) -> None:
    draft = _saved(ada, 3)
    drafts.save(draft, based_on=4, edit=SetFields(minutes=30), by=grace)
    loaded.clear()
    look = drafts.Look(draft)
    assert look.revision.number == 5 and look.node is not None
    assert look.contributors == [ada, grace]
    assert loaded == [5]


def test_looks_read_each_drafts_latest_revision_alone(
    indexed: None, ada: User, loaded: list[int]
) -> None:
    draft = _saved(ada, 4)
    loaded.clear()
    (look,) = drafts.looks([draft]).values()
    assert (look.revision.number, look.contributors) == (5, [ada])
    assert loaded == [5]
