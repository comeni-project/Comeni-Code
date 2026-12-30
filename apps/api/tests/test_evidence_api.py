"""The account keeps its evidence log (M8.2 D4): stored, never derived, only its own."""

import json
import uuid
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


def test_a_batch_is_kept_and_answered_with_the_logs_fingerprint(ada: Client) -> None:
    entries = [answer(), answer(node="k-mers")]
    answered = post(ada, entries)
    assert answered.status_code == 200, answered.content
    either = int(entries[0]["id"].replace("-", ""), 16) ^ int(entries[1]["id"].replace("-", ""), 16)
    assert answered.json() == {"evidence": f"{either:032x}"}


# ── The server keeps what it is given (self-hosting part 2, A4) ────────────────────────────────


@pytest.mark.parametrize(
    "strange",
    [
        {"v": 9, "kind": "dreamt", "colour": {"of": ["the", 1.5, None, True]}},
        {"at": "yesterday"},
        {"node": None},
        {"check": "a NUL \x00, half a pair \ud800 and 日本"},
        {"hints": 123456789012345678901234567890},
    ],
    ids=["a later kind", "no time", "no node", "odd text", "a long number"],
)
def test_what_the_server_cannot_read_is_kept_and_blocks_nothing(
    ada: Client, strange: dict[str, Any]
) -> None:
    entries = [answer(), answer(**strange), answer()]
    assert post(ada, entries).status_code == 200
    assert newer(ada).json()["entries"] == entries
    assert ada.get("/api/account/export").json()["evidence"] == entries


def with_id(identity: object) -> dict[str, Any]:
    return answer(id=identity)


@pytest.mark.parametrize(
    "wrong",
    [
        *("text", 7, None, [], {}),
        *(with_id("not-a-uuid"), with_id(7), with_id(None)),
        # Read as a number by one side and not by the other, so the two could never agree.
        *(with_id("0123abcd000040008000000000000000"), with_id("{0123abcd-0000-4000-8000-0}")),
        answer(check="x" * 16_384),
    ],
    ids=lambda wrong: repr(wrong)[:60],
)
def test_what_is_no_entry_refuses_the_batch_naming_its_place(ada: Client, wrong: Any) -> None:
    refused = post(ada, [answer(), wrong])
    assert (refused.status_code, refused.json()["code"]) == (422, "CA0115")
    assert "entry 1" in refused.json()["detail"]
    assert Evidence.objects.count() == 0


def test_a_number_json_does_not_have_is_refused(ada: Client) -> None:
    """Python would read `NaN` and write it back, and no browser could then read the page."""
    entry = json.dumps(answer(hints=float("nan")))
    body = f'{{"account": "{account()}", "entries": [{entry}]}}'
    refused = ada.post(URL, body, content_type="application/json")
    assert (refused.status_code, refused.json()["code"]) == (422, "CA0115")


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
    assert Evidence.objects.count() == 0


@pytest.mark.parametrize("at", ["2031-01-01T00:00:00.000Z", "1999-01-01T00:00:00.000Z"])
def test_a_wrong_clock_loses_no_answer(ada: Client, at: str) -> None:
    """#615: the server derives nothing from the date, so it refuses none."""
    assert post(ada, [answer(at=at)]).status_code == 200
    assert newer(ada).json()["entries"][0]["at"] == at


def test_get_after_pages_by_1000(ada: Client) -> None:
    for _ in range(10):
        post(ada, [answer() for _ in range(100)])
    post(ada, [answer()])
    first = newer(ada).json()
    assert len(first["entries"]) == 1000
    assert (first["seen"], first["more"]) == (Evidence.objects.order_by("seq")[999].seq, True)
    rest = newer(ada, first["seen"]).json()
    assert len(rest["entries"]) == 1 and rest["more"] is False
    assert rest["evidence"] == first["evidence"] == ada.get("/api/me").json()["evidence"]
    # Nothing newer: the place to ask from next is where it was.
    level = newer(ada, rest["seen"]).json()
    assert (level["entries"], level["seen"]) == ([], rest["seen"])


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
    assert newer(client, email="grace@example.org").json()["entries"] == []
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
        payload="{}",
    )
    prune_unverified()
    assert Evidence.objects.count() == 0


def test_me_says_the_logs_fingerprint(client: Client) -> None:
    assert client.get("/api/me").json()["evidence"] is None  # signed out
    member()
    signed_in(client)
    assert client.get("/api/me").json()["evidence"] == "0" * 32  # none held
    held = post(client, [answer(), answer()]).json()["evidence"]
    assert client.get("/api/me").json()["evidence"] == held != "0" * 32


def test_another_accounts_answers_are_not_in_it(ada: Client) -> None:
    mine = post(ada, [answer()]).json()["evidence"]
    member("grace@example.org")
    grace = Client()
    signed_in(grace, "grace@example.org")
    post(grace, [answer()], "grace@example.org")
    assert ada.get("/api/me").json()["evidence"] == mine
