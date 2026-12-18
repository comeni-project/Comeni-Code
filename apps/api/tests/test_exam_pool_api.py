"""GET /api/nodes/{node_id}/exam (M8.3 P5): a node's exam pool, which placement asks from.

Exam answers are not a secret in v1 (M4E.6): the browser grades. Needs Compose's Postgres.
"""

from pathlib import Path
from typing import Any

import pytest
from django.test import Client
from pytest_django import DjangoAssertNumQueries

from code_api.content.index import rebuild_index

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "salmon"

pytestmark = pytest.mark.django_db


@pytest.fixture
def index() -> None:
    rebuild_index(FIXTURES)


def pool(client: Client, node: str) -> Any:
    response = client.get(f"/api/nodes/{node}/exam")
    assert response.status_code == 200, response.content
    return response.json()


def test_a_pool_comes_back_in_file_order_with_its_answers(client: Client, index: None) -> None:
    questions = pool(client, "tpm")["questions"]
    assert [question["id"] for question in questions] == [
        "tpm-sums-to",
        "tpm-or-count",
        "twice-as-long",
        "tpm-of-a",
        "tpm-steps",
        "tpm-unit-name",
    ]
    by_id = {question["id"]: question for question in questions}
    assert by_id["tpm-sums-to"]["answer"] == 1000000
    assert by_id["tpm-sums-to"]["stem"][0]["kind"] == "text"
    assert by_id["tpm-of-a"]["unit"] == "TPM"
    assert by_id["tpm-of-a"]["tolerance"] == 1
    assert by_id["tpm-unit-name"]["accept"] == ["transcripts per million mapped"]
    assert len(by_id["tpm-steps"]["steps"]) == 4


def test_a_question_takes_its_nodes_level_unless_it_names_one(client: Client, index: None) -> None:
    levels = {q["id"]: q["level"] for q in pool(client, "tpm")["questions"]}
    assert levels["tpm-sums-to"] == "introductory"
    assert levels["tpm-or-count"] == "foundations"


def test_a_wrong_option_names_its_misconception(client: Client, index: None) -> None:
    (question,) = [q for q in pool(client, "tpm")["questions"] if q["id"] == "tpm-or-count"]
    assert [option["misconception"] for option in question["options"]] == [
        None,
        "TPM is not a count of reads",
        None,
    ]


def test_the_pool_holds_the_figures_its_stems_and_options_place(
    client: Client, index: None
) -> None:
    assert [figure["stem"] for figure in pool(client, "tpm")["figures"]] == ["two-transcripts"]
    stems = {figure["stem"] for figure in pool(client, "de-bruijn-graphs")["figures"]}
    assert stems == {
        "error-bubble",
        "options-tip",
        "options-bubble",
        "options-clean",
        "options-loop",
    }


def test_a_node_with_no_pool_answers_empty_lists(client: Client, index: None) -> None:
    assert pool(client, "splicing") == {"questions": [], "figures": [], "images": []}


def test_an_unknown_node_is_404_ca0002(client: Client, index: None) -> None:
    response = client.get("/api/nodes/nope/exam")
    assert response.status_code == 404
    assert response.json()["code"] == "CA0002"


def test_before_any_build_it_is_503(client: Client) -> None:
    assert client.get("/api/nodes/tpm/exam").status_code == 503


def test_a_pool_costs_four_queries(
    client: Client, index: None, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    with django_assert_num_queries(4):
        pool(client, "tpm")
