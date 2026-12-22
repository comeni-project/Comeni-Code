"""Figure answers and figure options through the index, the node API and a draft (M6.6b spec,
M6FA.1, M6FA.3). Needs Compose's Postgres."""

import shutil
from pathlib import Path
from typing import Any

import pytest
from django.test import Client
from places import SALMON

from code_api.accounts.models import User
from code_api.content import live
from code_api.content.index import rebuild_index
from code_api.drafts import services as drafts

pytestmark = pytest.mark.django_db

DBG = "algorithms/de-bruijn-graphs"
PATH = ["ACG", "CGT", "GTT", "TTA", "TAG"]
TRACE = """component: kmer-graph
alt: A de Bruijn graph of six 3-mers from four reads; one path spells ACGTTAG.
data:
  reads:
    - {sequence: ACGTT}
    - {sequence: CGTTA}
    - {sequence: GTTAG}
    - {sequence: CGTC}
  k: 3
  highlight: none
interact: {task: trace, spells: ACGTTAG}
"""
TRY = """  - id: trace-the-path
    kind: figure
    ask: Trace the path that spells ACGTTAG.
    figure: trace-path
    hints:
      - Each step adds one letter.
    rationale: ACG, then T, T, A and G.
"""


def with_trace(tmp_path: Path) -> Path:
    """The Salmon fixtures, whose de Bruijn page holds the trace try after green-path (M6FA.8)."""
    root = tmp_path / "salmon"
    shutil.copytree(SALMON, root)
    return root


@pytest.fixture
def client(ada: User) -> Client:
    client = Client()
    client.force_login(ada)
    return client


def test_the_node_api_sends_the_task_and_its_answer(tmp_path: Path) -> None:
    build = rebuild_index(with_trace(tmp_path))
    assert build.outcome == "applied", build.problems
    page = Client().get("/api/nodes/de-bruijn-graphs").json()
    figure = next(f for f in page["figures"] if f["stem"] == "trace-path")
    assert figure["interact"] == {"task": "trace", "spells": "ACGTTAG"}
    assert figure["derived"]["answer"]["accept"] == [PATH]
    question = next(q for q in page["questions"] if q["id"] == "trace-the-path")
    assert (question["answer"]["kind"], question["figure"]) == ("figure", "trace-path")
    assert question["answer"]["accept"] == [PATH]


def test_the_index_gives_the_node_back_with_its_answers(tmp_path: Path) -> None:
    rebuild_index(with_trace(tmp_path))
    node = live.node("de-bruijn-graphs")
    assert node is not None
    answer = next(q for q in node.questions if q.id == "trace-the-path").answer
    assert getattr(answer, "accept", None) == (tuple(PATH),)


def test_figure_options_reach_the_page(tmp_path: Path) -> None:
    root = with_trace(tmp_path)
    folder = root / DBG
    plain = TRACE.replace("interact: {task: trace, spells: ACGTTAG}\n", "")
    (folder / "figures" / "plain-a.yaml").write_text(plain, encoding="utf-8")
    (folder / "figures" / "plain-b.yaml").write_text(
        plain.replace("CGTC", "CGTA"), encoding="utf-8"
    )
    node = (folder / "node.yaml").read_text(encoding="utf-8")
    options = (
        "  - id: which-drawing\n    kind: choice\n    ask: Which graph branches at CGT?\n"
        "    options:\n      - {figure: plain-a, right: true}\n      - {figure: plain-b}\n"
        "    hints:\n      - Look for two ways out.\n    rationale: Only one branches.\n"
    )
    (folder / "node.yaml").write_text(
        node + options if node.endswith("\n") else node, encoding="utf-8"
    )
    body = (folder / "body.md").read_text(encoding="utf-8")
    (folder / "body.md").write_text(body + "\n:::{try} which-drawing\n:::\n", encoding="utf-8")
    build = rebuild_index(root)
    assert build.outcome == "applied", build.problems
    page = Client().get("/api/nodes/de-bruijn-graphs").json()
    question = next(q for q in page["questions"] if q["id"] == "which-drawing")
    assert [(o["text"], o["right"], o["figure"]) for o in question["answer"]["options"]] == [
        ("", True, "plain-a"),
        ("", False, "plain-b"),
    ]


def save_question(client: Client, draft: str, question: dict[str, Any], revision: int) -> Any:
    """Replace the trace try's block with `question`, through the content API."""
    page = client.get(f"/api/studio/drafts/{draft}").json()
    at = next(
        i for i, b in enumerate(page["node"]["blocks"]) if b.get("question") == "trace-the-path"
    )
    return client.post(
        f"/api/studio/drafts/{draft}/edits",
        {
            "revision": revision,
            "edit": {
                "kind": "update-block",
                "at": at,
                "block": {"kind": "try", "question": question["id"]},
                "question": question,
            },
        },
        content_type="application/json",
    )


def test_a_draft_saves_a_figure_question(client: Client, ada: User, tmp_path: Path) -> None:
    rebuild_index(with_trace(tmp_path))
    draft = drafts.open_existing("de-bruijn-graphs", by=ada)
    question = {
        "id": "trace-the-path",
        "ask": "Trace the path that spells ACGTTAG, k-mer by k-mer.",
        "figure": "trace-path",
        "answer": {"kind": "figure", "figure": "trace-path"},
        "hints": ["Each step adds one letter."],
        "rationale": "ACG, then T, T, A and G.",
    }
    saved = save_question(client, str(draft.public_id), question, revision=1)
    assert saved.status_code == 200, saved.content
    got = client.get(f"/api/studio/drafts/{draft.public_id}").json()
    asked = next(q for q in got["node"]["questions"] if q["id"] == "trace-the-path")
    assert (asked["answer"]["kind"], asked["figure"], asked["ask"]) == (
        "figure",
        "trace-path",
        question["ask"],
    )
    figure = next(f for f in got["node"]["figures"] if f["stem"] == "trace-path")
    assert figure["derived"]["answer"]["accept"] == [PATH]


def test_a_draft_saves_figure_options(client: Client, ada: User, tmp_path: Path) -> None:
    rebuild_index(with_trace(tmp_path))
    draft = drafts.open_existing("de-bruijn-graphs", by=ada)
    question = {
        "id": "trace-the-path",
        "ask": "Which drawing is the reads' own graph?",
        "answer": {
            "kind": "choice",
            "options": [{"text": "", "figure": "kmer-path", "right": True}, {"text": "Neither"}],
        },
        "hints": ["Look for two ways out."],
        "rationale": "Only one branches.",
    }
    saved = save_question(client, str(draft.public_id), question, revision=1)
    assert saved.status_code == 200, saved.content
    got = client.get(f"/api/studio/drafts/{draft.public_id}").json()
    asked = next(q for q in got["node"]["questions"] if q["id"] == "trace-the-path")
    assert [(o["text"], o["figure"], o["right"]) for o in asked["answer"]["options"]] == [
        ("", "kmer-path", True),
        ("Neither", None, False),
    ]


def test_a_figure_is_made_for_a_question(client: Client, ada: User) -> None:
    """M6FA.7: the composer's New figure for a question adds the file and answers it, no block."""
    rebuild_index(SALMON)
    draft = drafts.open_existing("de-bruijn-graphs", by=ada)
    added = client.post(
        f"/api/studio/drafts/{draft.public_id}/edits",
        {
            "revision": 1,
            "edit": {"kind": "add-figure", "text": TRACE, "question": "spell-the-path"},
        },
        content_type="application/json",
    )
    assert added.status_code == 200, added.content
    node = added.json()["draft"]["node"]
    asked = next(q for q in node["questions"] if q["id"] == "spell-the-path")
    assert (asked["answer"]["kind"], asked["figure"]) == ("figure", "kmer-graph")
    assert not any(b.get("file") == "kmer-graph" for b in node["blocks"])


def test_the_node_api_leaves_out_a_figure_only_an_exam_places() -> None:
    """#411: the page never draws a figure only an exam question places, nor its key."""
    rebuild_index(SALMON)
    stems = {f["stem"] for f in Client().get("/api/nodes/de-bruijn-graphs").json()["figures"]}
    assert "trace-path" in stems  # a try's
    assert "error-bubble" not in stems
