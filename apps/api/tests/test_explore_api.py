"""GET /api/explore (M8.9 spec, X5): everything there is to learn, in one request."""

from pathlib import Path

import pytest
from django.test import Client
from pytest_django import DjangoAssertNumQueries

from code_api.content.index import rebuild_index
from code_api.content.models import Node
from code_schema import read_content

FIXTURES = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "salmon"
CONTENT = read_content(FIXTURES)

pytestmark = pytest.mark.django_db


def test_every_topic_with_what_it_needs(client: Client) -> None:
    rebuild_index(FIXTURES)
    body = client.get("/api/explore").json()
    topics = {topic["id"]: topic for topic in body["topics"]}
    assert topics.keys() == CONTENT.nodes.keys()
    for node_id, topic in topics.items():
        assert topic["needs"] == [need.node for need in CONTENT.nodes[node_id].needs]
    assert topics["k-mers"]["region"] == {"id": "sequence-analysis", "name": "Sequence analysis"}
    assert body["tracks"] == []


def test_topics_come_by_subject_then_level(client: Client) -> None:
    rebuild_index(FIXTURES)
    topics = client.get("/api/explore").json()["topics"]
    regions = list(dict.fromkeys(topic["region"]["id"] for topic in topics))
    assert regions == list(CONTENT.regions)
    statistics = [topic["id"] for topic in topics if topic["region"]["id"] == "statistics"]
    assert statistics == [
        "probability",
        "likelihood",
        "mixture-models",
        "em-algorithm",
        "abundance-uncertainty",
        "variational-bayes-em",
    ]


def test_the_questions_it_asks_do_not_grow_with_the_topics(
    client: Client, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    rebuild_index(FIXTURES)
    with django_assert_num_queries(3):
        client.get("/api/explore")


def test_nothing_built_is_said(client: Client) -> None:
    Node.objects.all().delete()
    assert client.get("/api/explore").status_code == 503
