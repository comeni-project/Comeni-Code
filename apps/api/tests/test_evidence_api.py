"""The account keeps its evidence log (M8.2 D4): stored, never derived, only its own."""

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from django.test import Client
from test_account_api import member, signed_in

from code_api.accounts.models import User
from code_api.learning.models import Evidence

pytestmark = pytest.mark.django_db

URL = "/api/account/evidence"


def answer(node: str = "tpm", **overrides: Any) -> dict[str, Any]:
    entry = {
        "id": str(uuid.uuid4()),
        "v": 1,
        "at": "2026-12-15T10:00:00.000Z",
        "node": node,
        "kind": "answer",
        "check": "kmer-count",
        "right": True,
        "hints": 0,
        "misconception": None,
        "stepBack": None,
    }
    return entry | overrides


def account(email: str = "ada@example.org") -> str:
    return str(User.objects.get(email=email).public_id)


def post(client: Client, entries: list[dict[str, Any]], email: str = "ada@example.org") -> Any:
    """Send a batch as the browser does: naming the account whose entries they are."""
    body = {"account": account(email), "entries": entries}
    return client.post(URL, body, content_type="application/json")


def newer(client: Client, after: int = 0, email: str = "ada@example.org") -> Any:
    asked: dict[str, str | int] = {"account": account(email), "after": after}
    return client.get(URL, asked)


@pytest.fixture
def ada(client: Client) -> Client:
    member()
    signed_in(client)
    return client


def test_a_batch_is_stored_and_answers_the_highest_seq(ada: Client) -> None:
    entries = [
        answer(),
        {"id": str(uuid.uuid4()), "v": 1, "at": "2026-12-15T10:01:00Z", "node": "tpm",
         "kind": "shown", "check": "kmer-count"},
        {"id": str(uuid.uuid4()), "v": 1, "at": "2026-12-15T10:02:00Z", "node": "tpm",
         "kind": "known", "source": "own-word"},
        {"id": str(uuid.uuid4()), "v": 1, "at": "2026-12-15T10:03:00Z", "node": "tpm",
         "kind": "forgotten"},
    ]  # fmt: skip
    answered = post(ada, entries)
    assert answered.status_code == 200, answered.content
    assert answered.json() == {"seq": Evidence.objects.order_by("-seq").first().seq}  # type: ignore[union-attr]
    assert [row.kind for row in Evidence.objects.order_by("seq")] == [
        "answer",
        "shown",
        "known",
        "forgotten",
    ]


def test_a_resent_batch_adds_nothing(ada: Client) -> None:
    entries = [answer(), answer()]
    first = post(ada, entries).json()
    again = post(ada, entries)
    assert again.status_code == 200
    assert again.json() == first
    assert Evidence.objects.count() == 2


def test_a_batch_over_100_is_refused_ca0115_and_nothing_is_stored(ada: Client) -> None:
    answered = post(ada, [answer() for _ in range(101)])
    assert answered.status_code == 422
    assert answered.json()["code"] == "CA0115"
    assert answered.json()["entry"] is None
    assert Evidence.objects.count() == 0


def test_an_invalid_entry_is_refused_ca0115_naming_its_index(ada: Client) -> None:
    entries = [answer(), answer(), answer(), answer(hints=21)]
    answered = post(ada, entries)
    assert answered.status_code == 422
    body = answered.json()
    assert body["code"] == "CA0115"
    assert "entry 3" in body["detail"]
    assert body["entry"] == 3  # the browser stops resending that one (final review)
    assert Evidence.objects.count() == 0


@pytest.mark.parametrize(
    "wrong",
    [
        {"v": 2},
        {"kind": "guess"},
        {"node": "x" * 201},
        {"check": "x" * 201},
        {"id": "not-a-uuid"},
        {"hints": -1},
    ],
)
def test_each_invalid_field_is_refused(ada: Client, wrong: dict[str, Any]) -> None:
    assert post(ada, [answer(**wrong)]).json()["code"] == "CA0115"


@pytest.mark.parametrize("at", ["2031-01-01T00:00:00.000Z", "1999-01-01T00:00:00.000Z"])
def test_a_wrong_clock_loses_no_answer(ada: Client, at: str) -> None:
    """#615: the server derives nothing from the date, so it refuses none."""
    assert post(ada, [answer(at=at)]).status_code == 200
    assert newer(ada).json()["entries"][0]["at"] == at


@pytest.mark.parametrize(
    "at", ["yesterday", "", 1767090000, "0001-01-01T00:00:00+23:00", "9999-12-31T23:59:59-23:00"]
)
def test_what_is_not_a_time_is_refused_not_a_500(ada: Client, at: object) -> None:
    refused = post(ada, [answer(at=at)])
    assert (refused.status_code, refused.json()["code"]) == (422, "CA0115")


def test_a_node_missing_from_the_index_is_kept(ada: Client) -> None:
    assert post(ada, [answer(node="a-node-that-never-was")]).status_code == 200
    assert Evidence.objects.get().node == "a-node-that-never-was"


def test_get_after_pages_by_1000_with_next(ada: Client) -> None:
    for _ in range(10):
        post(ada, [answer() for _ in range(100)])
    post(ada, [answer()])
    first = newer(ada).json()
    assert len(first["entries"]) == 1000
    assert first["next"] == Evidence.objects.order_by("seq")[999].seq
    rest = newer(ada, first["next"]).json()
    assert len(rest["entries"]) == 1
    assert rest["next"] is None


def test_get_hands_back_each_entry_as_written(ada: Client) -> None:
    entry = answer(misconception="TPM is not a count of reads", hints=2)
    post(ada, [entry])
    [back] = newer(ada).json()["entries"]
    assert {key: back[key] for key in entry} == entry


def test_times_come_back_in_the_order_they_went(ada: Client) -> None:
    """#620: the browser compares times as text, and `10:00:00Z` sorts after `10:00:00.500Z`."""
    times = [f"2026-12-15T10:00:00.{ms}Z" for ms in ("000", "001", "500")]
    post(ada, [answer(at=at) for at in times])
    back = [entry["at"] for entry in newer(ada).json()["entries"]]
    assert back == times and sorted(back) == times


def test_one_account_never_reads_anothers_evidence(client: Client) -> None:
    member()
    signed_in(client)
    post(client, [answer()])
    client.logout()
    member("grace@example.org")
    signed_in(client, "grace@example.org")
    assert newer(client, email="grace@example.org").json() == {"entries": [], "next": None}
    post(client, [answer()], "grace@example.org")
    assert Evidence.objects.count() == 2


def test_a_tab_still_showing_another_account_neither_sends_nor_fetches(client: Client) -> None:
    """Ada's tab is still open when Grace signs in from a second one: the cookie is Grace's now."""
    member()
    member("grace@example.org")
    signed_in(client, "grace@example.org")
    post(client, [answer()], "grace@example.org")
    for refused in (post(client, [answer()]), newer(client)):
        assert (refused.status_code, refused.json()["code"]) == (409, "CA0117")
    assert Evidence.objects.count() == 1


def test_signed_out_is_401(client: Client) -> None:
    member()
    assert post(client, [answer()]).status_code == 401
    assert newer(client).status_code == 401


def test_post_needs_csrf() -> None:
    client = Client(enforce_csrf_checks=True)
    client.force_login(member())
    assert post(client, [answer()]).status_code == 403
    assert Evidence.objects.count() == 0


def test_61st_batch_in_a_minute_is_429_ca0116(ada: Client) -> None:
    for _ in range(60):
        assert post(ada, [answer()]).status_code == 200
    refused = post(ada, [answer()])
    assert refused.status_code == 429
    assert refused.json()["code"] == "CA0116"


# Export, deletion and /api/me (M8.2 D4, D5).


def test_export_holds_the_evidence_in_seq_order(ada: Client) -> None:
    sent = [answer(), answer(node="k-mers"), answer(right=False)]
    post(ada, sent)
    data = ada.get("/api/account/export").json()
    assert data["format"] == 1
    assert [entry["id"] for entry in data["evidence"]] == [entry["id"] for entry in sent]


def test_anonymise_deletes_the_evidence(ada: Client) -> None:
    post(ada, [answer()])
    assert ada.post("/api/account/delete").status_code == 204
    assert Evidence.objects.count() == 0


def test_pruning_an_unverified_account_deletes_its_evidence() -> None:
    from test_prune_unverified import account

    from code_api.accounts.services import prune_unverified

    stale = account("stale@example.org", days=8)
    Evidence.objects.create(
        user=stale,
        client_id=uuid.uuid4(),
        at=datetime.now(UTC),
        node="tpm",
        kind="forgotten",
        payload={},
    )
    prune_unverified()
    assert Evidence.objects.count() == 0


def test_me_says_the_highest_seq(client: Client) -> None:
    assert client.get("/api/me").json()["evidence_seq"] is None  # signed out
    member()
    signed_in(client)
    assert client.get("/api/me").json()["evidence_seq"] is None  # none held
    seq = post(client, [answer(), answer()]).json()["seq"]
    assert client.get("/api/me").json()["evidence_seq"] == seq


def test_a_time_with_no_zone_is_refused_not_a_500(ada: Client) -> None:
    answered = post(ada, [answer(at="2026-12-15T10:00:00")])
    assert answered.status_code == 422
    assert answered.json()["code"] == "CA0115"


def unsure(**overrides: Any) -> dict[str, Any]:
    """*I don't know*, said to an exam question in placement (M8.3 P4): a new kind, so a new v."""
    entry = {
        "id": str(uuid.uuid4()),
        "v": 2,
        "at": "2026-12-18T10:00:00.000Z",
        "node": "k-mers",
        "kind": "unsure",
        "check": "count-k-mers",
    }
    return entry | overrides


def test_unsure_is_kept_handed_back_and_exported_as_written(ada: Client) -> None:
    entry = unsure()
    assert post(ada, [entry]).status_code == 200
    [back] = newer(ada).json()["entries"]
    [exported] = ada.get("/api/account/export").json()["evidence"]
    for held in (back, exported):
        assert {key: held[key] for key in entry if key != "at"} == {
            key: entry[key] for key in entry if key != "at"
        }


def test_unsure_is_refused_at_version_1(ada: Client) -> None:
    assert post(ada, [unsure(v=1)]).json()["code"] == "CA0115"


def test_placement_can_make_a_node_known(ada: Client) -> None:
    entry = {
        "id": str(uuid.uuid4()),
        "v": 1,
        "at": "2026-12-18T10:00:00.000Z",
        "node": "k-mers",
        "kind": "known",
        "source": "placement",
    }
    assert post(ada, [entry]).status_code == 200


def shown_by_a_test(**overrides: Any) -> dict[str, Any]:
    """What a self-test showed of one topic (M8.7 spec, S5)."""
    entry = {
        "id": str(uuid.uuid4()),
        "v": 3,
        "at": "2026-12-19T10:00:00.000Z",
        "node": "k-mers",
        "kind": "tested",
        "result": "not-yet",
    }
    return entry | overrides


def test_a_self_tests_result_is_kept_at_version_3(ada: Client) -> None:
    assert (
        post(ada, [shown_by_a_test(result=r) for r in ("solid", "shaky", "not-yet")]).status_code
        == 200
    )
    kept = newer(ada).json()["entries"]
    assert [entry["result"] for entry in kept] == ["solid", "shaky", "not-yet"]


@pytest.mark.parametrize("wrong", [{"v": 1}, {"v": 2}, {"result": "failed"}])
def test_a_result_it_cannot_be_is_refused(ada: Client, wrong: dict[str, Any]) -> None:
    assert post(ada, [shown_by_a_test(**wrong)]).json()["code"] == "CA0115"


def test_a_self_test_can_make_a_node_known(ada: Client) -> None:
    entry = shown_by_a_test(v=1, kind="known", source="self-test")
    del entry["result"]
    assert post(ada, [entry]).status_code == 200


def opened_route(**overrides: Any) -> dict[str, Any]:
    """A route a learner opened, or took off their Home (M8.8 spec, H4)."""
    entry = {
        "id": str(uuid.uuid4()),
        "v": 4,
        "at": "2026-12-19T10:00:00.000Z",
        "node": "salmon",
        "kind": "route",
        "goals": ["salmon", "tpm"],
        "open": True,
    }
    return entry | overrides


def test_a_route_is_kept_as_written(ada: Client) -> None:
    assert post(ada, [opened_route(), opened_route(open=False)]).status_code == 200
    kept = newer(ada).json()["entries"]
    assert [(entry["goals"], entry["open"]) for entry in kept] == [
        (["salmon", "tpm"], True),
        (["salmon", "tpm"], False),
    ]


@pytest.mark.parametrize("wrong", [{"v": 1}, {"goals": []}, {"goals": ["a"] * 11}, {"open": "x"}])
def test_a_route_it_cannot_be_is_refused(ada: Client, wrong: dict[str, Any]) -> None:
    assert post(ada, [opened_route(**wrong)]).json()["code"] == "CA0115"
