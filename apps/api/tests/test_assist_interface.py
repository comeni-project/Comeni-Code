"""Assist's interface takes domain values and answers for many rows (part 10 spec, A4, A5)."""

import inspect
from typing import Any, get_type_hints

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from ninja import Schema

from code_api.assist import services as assist
from code_api.drafts import services as drafts

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("indexed")]


@pytest.mark.parametrize("name", ["ask", "accept", "discard", "save_figure", "check_figure"])
def test_a_service_takes_no_request_body(name: str) -> None:
    """A route reads its body into domain values; no service sees a Ninja schema."""
    hints = get_type_hints(getattr(assist, name))
    for given in hints.values():
        assert not (inspect.isclass(given) and issubclass(given, Schema)), (name, given)


def test_scores_for_many_drafts_are_one_query(ada: Any, grace: Any) -> None:
    many = [drafts.open_existing(node, by=ada) for node in ("tpm", "salmon", "gene-expression")]
    with CaptureQueriesContext(connection) as made:
        found = assist.scores(many)
    assert len(made) == 1 and set(found) == {draft.pk for draft in many}
