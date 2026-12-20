"""GET /api/nodes/{node_id}/exam (M8.3 P5): a node's exam pool, which placement asks from.

Exam answers are not a secret in v1 (M4E.6): the browser grades. Needs Compose's Postgres.
"""

from typing import Any

import pytest
from code_problems import QUESTION_KITS
from django.test import Client
from places import SALMON
from pytest_django import DjangoAssertNumQueries

from code_api.content import live
from code_api.content.index import rebuild_index

pytestmark = pytest.mark.django_db


@pytest.fixture
def index() -> None:
    rebuild_index(SALMON)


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
    assert by_id["tpm-sums-to"]["answer"]["value"] == 1000000
    assert by_id["tpm-sums-to"]["stem"][0]["kind"] == "text"
    assert by_id["tpm-of-a"]["answer"]["unit"] == "TPM"
    assert by_id["tpm-of-a"]["answer"]["tolerance"] == 1
    assert by_id["tpm-unit-name"]["answer"]["accept"] == ["transcripts per million mapped"]
    assert len(by_id["tpm-steps"]["answer"]["steps"]) == 4


def test_a_question_takes_its_nodes_level_unless_it_names_one(client: Client, index: None) -> None:
    body = pool(client, "tpm")
    levels = {q["id"]: q["level"] or body["level"] for q in body["questions"]}
    assert levels["tpm-sums-to"] == "introductory"
    assert levels["tpm-or-count"] == "foundations"


def test_a_wrong_option_names_its_misconception(client: Client, index: None) -> None:
    (question,) = [q for q in pool(client, "tpm")["questions"] if q["id"] == "tpm-or-count"]
    assert [option["misconception"] for option in question["answer"]["options"]] == [
        "",
        "TPM is not a count of reads",
        "",
    ]


def test_the_pool_holds_the_figures_its_stems_and_options_place(
    client: Client, index: None
) -> None:
    assert [figure["stem"] for figure in pool(client, "tpm")["figures"]] == ["two-transcripts"]
    stems = {figure["stem"] for figure in pool(client, "de-bruijn-graphs")["figures"]}
    # One a file holds, and the four its question draws as options (M8.6).
    assert stems == {
        "error-bubble",
        "which-graph--1",
        "which-graph--2",
        "which-graph--3",
        "which-graph--4",
    }


def test_a_node_with_no_pool_answers_empty_lists(client: Client, index: None) -> None:
    assert pool(client, "splicing") == {
        "questions": [],
        "level": "foundations",
        "figures": [],
        "images": [],
    }


def test_an_unknown_node_is_404_ca0002(client: Client, index: None) -> None:
    response = client.get("/api/nodes/nope/exam")
    assert response.status_code == 404
    assert response.json()["code"] == "CA0002"


def test_before_any_build_it_is_503(client: Client) -> None:
    assert client.get("/api/nodes/tpm/exam").status_code == 503


def test_a_pool_costs_one_query(
    client: Client, index: None, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    live.current()  # read once per build; a request then asks only its id
    with django_assert_num_queries(1):
        pool(client, "tpm")


# ── A question that varies (M8.6 spec, V4) ──────────────────────────────────────────────────────


def seeded(client: Client, seed: str) -> Any:
    response = client.get(f"/api/nodes/de-bruijn-graphs/exam?seed={seed}")
    assert response.status_code == 200, response.content
    return response.json()


def test_one_seed_always_draws_one_pool_and_another_draws_another(
    client: Client, index: None
) -> None:
    assert seeded(client, "7") == seeded(client, "7")
    assert seeded(client, "7") != seeded(client, "8")
    assert pool(client, "de-bruijn-graphs") == seeded(client, "0")


def test_a_drawn_question_reads_as_a_written_one(client: Client, index: None) -> None:
    body = seeded(client, "18446744073709551615")
    by_id = {question["id"]: question for question in body["questions"]}
    count = by_id["kmers-of-a-read"]
    assert count["answer"]["kind"] == "number"
    assert count["rationale"].endswith(f"= {count['answer']['value']:.0f}.")
    graphs = by_id["which-graph"]
    assert sum(option["right"] for option in graphs["answer"]["options"]) == 1
    drawn = {figure["stem"]: figure for figure in body["figures"]}
    for option in graphs["answer"]["options"]:
        figure = drawn[option["figure"]]
        assert figure["derived"]["edges"] and figure["alt"]
    assert "{{" not in str(body)


def test_a_question_that_does_not_vary_is_the_same_at_every_seed(
    client: Client, index: None
) -> None:
    one, two = (
        next(q for q in seeded(client, seed)["questions"] if q["id"] == "error-bubble")
        for seed in ("1", "2")
    )
    assert one == two


@pytest.mark.parametrize("seed", ["-1", "two", "18446744073709551616", "1.5"])
def test_a_seed_that_is_no_number_is_ca0011(client: Client, index: None, seed: str) -> None:
    response = client.get(f"/api/nodes/tpm/exam?seed={seed}")
    assert response.status_code == 422
    assert response.json()["code"] == "CA0011"


def test_a_question_whose_kit_is_gone_is_left_out_and_the_pool_stands(
    client: Client, index: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The index outlives a release of the app: one question cannot take the pool with it."""
    kits = {name: kit for name, kit in QUESTION_KITS.items() if name != "kmer-count"}
    monkeypatch.setattr("code_schema.variants.QUESTION_KITS", kits)
    questions = pool(client, "de-bruijn-graphs")["questions"]
    assert [q["id"] for q in questions] == ["error-bubble", "which-graph", "spell-a-walk"]


# ── Several topics' pools at once, for a self-test (M8.7 spec, S6) ─────────────────────────────


def pools(client: Client, *nodes: str, seed: str = "3") -> Any:
    asked = "&".join(f"node={node}" for node in nodes)
    return client.get(f"/api/exam?{asked}&seed={seed}")


def test_several_pools_come_in_the_order_asked_each_as_its_own(client: Client, index: None) -> None:
    found = pools(client, "tpm", "de-bruijn-graphs", "k-mers").json()
    assert [pool["node"] for pool in found] == ["tpm", "de-bruijn-graphs", "k-mers"]
    for pool in found:
        alone = client.get(f"/api/nodes/{pool['node']}/exam?seed=3").json()
        assert {key: pool[key] for key in alone} == alone


def test_a_topic_that_is_gone_is_left_out(client: Client, index: None) -> None:
    assert [pool["node"] for pool in pools(client, "nope", "tpm").json()] == ["tpm"]


def test_a_test_asks_for_fifteen_topics_at_most(client: Client, index: None) -> None:
    assert pools(client, *(["tpm"] * 16)).status_code == 422
    assert client.get("/api/exam").status_code == 422
    assert pools(client, "tpm", seed="x").json()["code"] == "CA0011"


def test_many_pools_cost_what_one_does(
    client: Client, index: None, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    live.current()  # read once per build; a request then asks only its id
    with django_assert_num_queries(1):
        pools(client, "tpm")
    with django_assert_num_queries(1):
        pools(client, "tpm", "k-mers", "probability", "likelihood", "de-bruijn-graphs")
