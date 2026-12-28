"""A connecting text's state is written only by a move of its table (states and writers spec,
S2): every move logs a review event, or the table says it does not."""

from dataclasses import fields
from typing import Any

import pytest
from places import SALMON
from runs import ran

from code_api.content.index import rebuild_index
from code_api.errors import RequestError
from code_api.jobs.models import Job
from code_api.tracks import _connecting as connecting
from code_api.tracks._moves import MOVES, TextChange, moved
from code_api.tracks.models import ConnectingText, RouteBundle, TextAction, TextState

pytestmark = pytest.mark.django_db


@pytest.fixture
def item(settings: Any) -> ConnectingText:
    settings.CODE_AI_MODEL = None
    settings.CODE_AI_API_KEY = None
    rebuild_index(SALMON)
    made: RouteBundle = connecting.request(["dna-and-genes"])
    ran(made.job_id, Job.State.REFUSED)
    return made.connecting_texts.earliest("pk")


def test_the_table_says_what_the_callers_did() -> None:
    every = set(TextState)
    assert {name: (set(m.starts), m.leaves, m.logs) for name, m in MOVES.items()} == {
        "edit": (every, "ready", True),
        "approve": ({"ready", "approved"}, "approved", True),
        "self-approve": ({"ready", "approved"}, "approved", True),
        "rewrite": (every, "rewriting", True),
        "rewritten": ({"rewriting"}, "ready", True),
        "generated": (every, "ready", False),
        "unrewritten": ({"rewriting"}, None, False),
    }
    assert {name for name, move in MOVES.items() if move.logs} == set(TextAction)


def test_a_change_cannot_carry_a_state() -> None:
    assert "state" not in {field.name for field in fields(TextChange)}


def test_the_moves_that_log_nothing_add_no_event(item: ConnectingText) -> None:
    moved(item, "generated", TextChange(text="From the model.", origin="model"))
    assert (item.state, item.version, item.events.count()) == ("ready", 1, 0)
    moved(item, "rewrite", TextChange(), by=None, note="clearer")
    moved(item, "unrewritten", TextChange())
    item.refresh_from_db()
    assert (item.state, item.version, item.events.count()) == ("ready", 2, 1)


def test_a_failed_rewrite_of_no_text_goes_back_to_pending(item: ConnectingText) -> None:
    moved(item, "rewrite", TextChange())
    moved(item, "unrewritten", TextChange())
    assert item.state == "pending"


def test_approving_what_is_not_written_is_refused(item: ConnectingText) -> None:
    with pytest.raises(RequestError, match="Write or generate text before approving."):
        moved(item, "approve", TextChange())
    item.refresh_from_db()
    assert (item.state, item.version) == ("pending", 1)


def test_a_move_that_leaves_the_text_leaves_its_flags(item: ConnectingText) -> None:
    # A refused generation leaves no text and no flags; rewriting it and failing keeps none.
    moved(item, "rewrite", TextChange())
    moved(item, "unrewritten", TextChange())
    item.refresh_from_db()
    assert (item.state, item.flags) == ("pending", [])
