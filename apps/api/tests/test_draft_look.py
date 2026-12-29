"""One request works each thing out once (part 10 spec, A4): a `Look` over one draft."""

from typing import Any

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from code_api.drafts import services as drafts

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("indexed")]


def revision_reads(made: CaptureQueriesContext) -> int:
    return sum('FROM "drafts_revision"' in q["sql"] for q in made.captured_queries)


def reads_of_a_look(draft: Any, ada: Any) -> int:
    look = drafts.Look(draft)
    with CaptureQueriesContext(connection) as made:
        assert look.revision.number == 1
        assert look.node is not None
        assert look.contributors == [ada]
        assert look.checklist
        assert look.revision.number == 1
    return revision_reads(made)


def test_a_look_asks_for_its_revisions_once(ada: Any, grace: Any) -> None:
    """Its latest revision once, its savers once (never every revision whole: the second audit),
    and every live draft's latest once (for the checks), however many drafts are live."""
    draft = drafts.open_existing("tpm", by=ada)
    alone = reads_of_a_look(draft, ada)
    for node_id in ("salmon", "gene-expression"):
        drafts.open_existing(node_id, by=grace)
    assert alone == reads_of_a_look(draft, ada) == 3


def test_checks_run_the_graph_rules_once(ada: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from code_api.drafts import _checks

    runs: list[int] = []
    real = _checks.graph_problems  # type: ignore[attr-defined]

    def counted(*args: Any, **kwargs: Any) -> Any:
        runs.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(_checks, "graph_problems", counted)
    look = drafts.Look(drafts.open_existing("tpm", by=ada))
    look.checklist, look.problems, look.by_question  # noqa: B018
    assert len(runs) == 2  # with the draft and without it, once (M6LD.2)


def test_looks_share_one_view_of_the_live_drafts(
    ada: Any, grace: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reading and parsing every live draft happens once for a list, not once per row."""
    from code_api.drafts import _checks

    one = drafts.open_existing("tpm", by=ada)
    two = drafts.open_existing("salmon", by=grace)
    calls: list[int] = []
    real = _checks.live_nodes

    def counted(*args: Any) -> Any:
        calls.append(1)
        return real(*args)

    monkeypatch.setattr(_checks, "live_nodes", counted)
    for look in drafts.looks([one, two]).values():
        look.checklist  # noqa: B018
    assert len(calls) == 1
