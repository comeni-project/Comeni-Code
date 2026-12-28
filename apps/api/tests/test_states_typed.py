"""Every state the API sends or takes is one of a closed list, so the web's types are its unions
(states and writers spec, S3)."""

import json
from pathlib import Path
from typing import Any

import pytest
from django.test import Client

from code_api.accounts.services import User

SCHEMAS = json.loads(Path(__file__).parents[1].joinpath("openapi.json").read_text())["components"][
    "schemas"
]


def _enum(schema: str, field: str) -> list[str]:
    """The words a field may hold: its enum, through a `$ref` or a union of them."""

    def words(found: dict[str, Any]) -> list[str]:
        if "$ref" in found:
            return words(SCHEMAS[found["$ref"].rsplit("/", 1)[1]])
        if "anyOf" in found:
            return [word for each in found["anyOf"] for word in words(each)]
        return list(found.get("enum", [found.get("const")]))

    return sorted(words(SCHEMAS[schema]["properties"][field]))


@pytest.mark.parametrize(
    ("schema", "field", "words"),
    [
        (
            "ContentRequestOut",
            "state",
            ["accepted", "declined", "implementing", "merged", "requested", "snoozed"],
        ),
        (
            "WorkItemOut",
            "stage",
            sorted(["accepted", "writing", "waiting for review", "approved", "live", "discarded"]),
        ),
        ("RouteTextOut", "state", ["approved", "flagged", "pending", "ready", "rewriting"]),
        ("RouteTextOut", "origin", ["model", "person"]),
        ("RouteTextOut", "kind", ["bridge", "introduction", "why"]),
        ("ContentRequestOut", "request_type", ["goal", "node"]),
    ],
)
def test_a_state_is_sent_as_its_list(schema: str, field: str, words: list[str]) -> None:
    assert _enum(schema, field) == words


@pytest.mark.django_db
def test_the_queue_refuses_a_state_there_is_not(client: Client, ada: User) -> None:
    client.force_login(ada)
    assert client.get("/api/studio/requests?state=bogus").status_code == 422
    assert client.get("/api/studio/requests?state=snoozed").status_code == 200
    assert client.get("/api/studio/requests").status_code == 200
