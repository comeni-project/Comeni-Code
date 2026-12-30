"""The assistant stores private turns and makes only normal, revision-bound proposals."""

import json
import uuid
from typing import Any

import pytest
from django.test import Client
from places import SALMON
from runs import ran

from code_api.ai import gateway
from code_api.ai import services as ai
from code_api.ai.gateway import Completion
from code_api.ai.models import AICall, Connection, SiteSetting
from code_api.assist.services import AssistantAction, AssistantSession, AssistantTurn, DraftProposal
from code_api.content.index import rebuild_index
from code_api.drafts import services as drafts
from code_api.jobs import lifecycle
from code_api.jobs.models import Job

pytestmark = pytest.mark.django_db


@pytest.fixture
def draft(client: Client, ada: Any, settings: Any) -> tuple[Any, Any]:
    settings.CODE_AI_MODEL = None
    settings.CODE_AI_API_KEY = None
    settings.CODE_AI_BASE_URL = None
    rebuild_index(SALMON, commit="assistant")
    opened = drafts.open_existing("salmon", by=ada)
    client.force_login(ada)
    return opened, ada


def configured() -> None:
    connection = Connection.objects.create(
        name="Local", kind="self-hosted", endpoint="http://local/v1"
    )
    SiteSetting.objects.create(
        site="default", same_as_default=False, connection=connection, model="openai/test"
    )


def create_session(client: Client, draft: Any) -> Any:
    response = client.post(
        "/api/studio/assistant/sessions",
        data=json.dumps({"draft_id": str(draft.public_id)}),
        content_type="application/json",
    )
    assert response.status_code == 200
    return response.json()


def send(client: Client, session: str, request_id: uuid.UUID | None = None) -> Any:
    return client.post(
        f"/api/studio/assistant/sessions/{session}/turns",
        data=json.dumps(
            {
                "request_id": str(request_id or uuid.uuid4()),
                "text": "Make the explanation clearer.",
            }
        ),
        content_type="application/json",
    )


def test_an_assistant_turn_creates_a_normal_proposal_once(
    client: Client,
    draft: tuple[Any, Any],
    monkeypatch: pytest.MonkeyPatch,
    django_capture_on_commit_callbacks: Any,
) -> None:
    opened, ada = draft
    configured()
    calls: list[list[dict[str, str]]] = []
    queued: list[str] = []

    def answer(route: Any, messages: list[dict[str, str]]) -> Completion:
        calls.append(messages)
        return Completion(
            json.dumps(
                {
                    "answer": "I can clarify that block.",
                    "actions": [
                        {"target": "block/0", "instruction": "Use shorter sentences."},
                        {"target": "block/0", "instruction": "Duplicate target."},
                        {"target": "block/999", "instruction": "Invented target."},
                    ],
                }
            ),
            8,
            3,
            None,
        )

    monkeypatch.setattr(gateway, "transport", answer)
    monkeypatch.setattr(
        "code_api.assist._running.enqueue", lambda identity: queued.append(identity)
    )
    session = create_session(client, opened)
    request_id = uuid.uuid4()
    with django_capture_on_commit_callbacks(execute=True):
        first = send(client, session["public_id"], request_id)
        second = send(client, session["public_id"], request_id)

    assert first.status_code == second.status_code == 200
    body = first.json()
    assert body["turns"][0]["state"] == "ready"
    assert body["turns"][0]["answer"] == "I can clarify that block."
    action = body["turns"][0]["actions"][0]
    assert action["target"] == "block/0"
    assert action["proposal_state"] == "queued"
    assert AssistantAction.objects.count() == DraftProposal.objects.count() == 1
    assert len(calls) == len(queued) == 1
    record = AICall.objects.get(site="assistant")
    assert record.user_id == ada.pk and record.draft == opened.public_id
    assert record.prompt_id == "author-assistant@1"
    assert "user_text" not in {field.name for field in AICall._meta.fields}


def test_provider_refusal_keeps_the_chat_available_without_an_action(
    client: Client,
    draft: tuple[Any, Any],
) -> None:
    opened, _ = draft
    session = create_session(client, opened)
    response = send(client, session["public_id"])
    assert response.status_code == 200
    turn = response.json()["turns"][0]
    assert turn["state"] == "refused" and turn["code"] == "CA0400"
    assert "No proposals were created" in turn["answer"]
    assert AssistantAction.objects.count() == DraftProposal.objects.count() == 0


def test_malformed_replies_create_no_proposal(
    client: Client,
    draft: tuple[Any, Any],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    opened, _ = draft
    configured()
    monkeypatch.setattr(
        gateway,
        "transport",
        lambda route, messages: Completion("not JSON", 1, 1, None),
    )
    session = create_session(client, opened)
    turn = send(client, session["public_id"]).json()["turns"][0]
    assert turn["state"] == "refused" and turn["code"] == "CA0406"
    assert AssistantAction.objects.count() == DraftProposal.objects.count() == 0


def test_sessions_are_private_to_their_creator(
    client: Client,
    draft: tuple[Any, Any],
    grace: Any,
) -> None:
    opened, _ = draft
    session = create_session(client, opened)
    client.force_login(grace)
    response = client.get(f"/api/studio/assistant/sessions/{session['public_id']}")
    assert (response.status_code, response.json()["code"]) == (404, "CA0412")
    assert AssistantSession.objects.count() == 1
    # Nor can anyone else write to it (#590's review).
    assert send(client, session["public_id"]).status_code == 404
    assert AssistantTurn.objects.count() == 0


def test_closed_drafts_cannot_receive_new_turns(
    client: Client,
    draft: tuple[Any, Any],
) -> None:
    opened, _ = draft
    session = create_session(client, opened)
    opened.state = "submitted"
    opened.save(update_fields=["state"])
    response = send(client, session["public_id"])
    assert response.status_code == 409
    assert response.json()["code"] == "CA0211"
    assert AssistantTurn.objects.count() == 0


def test_only_one_turn_can_run_per_session(
    client: Client,
    draft: tuple[Any, Any],
) -> None:
    opened, _ = draft
    session = create_session(client, opened)
    running(session)
    response = send(client, session["public_id"])
    assert response.status_code == 409
    assert response.json()["code"] == "CA0410"
    assert AICall.objects.count() == 0


def running(session: Any) -> AssistantTurn:
    """A first turn whose run is still going, as a slow call leaves it."""
    job = lifecycle.start("assistant-turn", by=None)
    ai.claim(job)
    return AssistantTurn.objects.create(
        session=AssistantSession.objects.get(public_id=session["public_id"]),
        number=1,
        request_id=uuid.uuid4(),
        user_text="The first request is still running.",
        job=job,
    )


def test_a_turn_left_unfinished_is_stuck_and_lets_the_next_one_through(
    client: Client, draft: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Part 9 spec, J5: a turn whose request died is not running forever."""
    opened, _ = draft
    session = create_session(client, opened)
    left = running(session)
    ran(left.job_id, stuck=True)
    left.refresh_from_db()
    assert (left.state, left.code) == ("failed", "CA0410")
    configured()
    answer = json.dumps({"answer": "Here is how.", "actions": []})
    monkeypatch.setattr(
        gateway, "transport", lambda route, messages: Completion(answer, 1, 1, None)
    )
    assert send(client, session["public_id"]).status_code == 200


def test_a_turn_whose_call_raises_ends_failed(
    client: Client, draft: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Review Focus 4: the job is finished failed before the error goes on."""
    opened, _ = draft
    session = create_session(client, opened)
    configured()

    def broken(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("the network went away")

    monkeypatch.setattr("code_api.ai.services.call", broken)
    with pytest.raises(RuntimeError):
        send(client, session["public_id"])
    [turn] = AssistantTurn.objects.all()
    assert turn.job.state == Job.State.FAILED and turn.job.finished_at is not None


def test_a_dead_turn_is_not_replayed_to_the_model(
    client: Client, draft: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The final review: a turn whose request died has no answer; sending it as an empty
    assistant message would make some providers refuse every later turn in the session."""
    opened, _ = draft
    session = create_session(client, opened)
    left = running(session)
    ran(left.job_id, stuck=True)
    configured()
    seen: list[Any] = []
    answer = json.dumps({"answer": "Here is how.", "actions": []})

    def transport(route: Any, messages: Any) -> Completion:
        seen.extend(messages)
        return Completion(answer, 1, 1, None)

    monkeypatch.setattr(gateway, "transport", transport)
    assert send(client, session["public_id"]).status_code == 200
    assert all(message["content"] for message in seen)
    assert left.user_text not in [message["content"] for message in seen]


def test_an_answer_that_comes_after_the_turn_went_stuck_is_not_kept(
    client: Client, draft: tuple[Any, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """#583: a turn that reads failed shows no answer and queues no proposal."""
    opened, _ = draft
    session = create_session(client, opened)
    configured()
    action = {"target": "block/0", "instruction": "Tighten."}
    reply = {"answer": "Here is how.", "actions": [action]}

    def slow(route: Any, messages: Any) -> Completion:
        [turn] = AssistantTurn.objects.all()
        ran(turn.job_id, stuck=True)  # the call outlived the turn's deadline
        return Completion(json.dumps(reply), 1, 1, None)

    monkeypatch.setattr(gateway, "transport", slow)
    assert send(client, session["public_id"]).status_code == 200
    [turn] = AssistantTurn.objects.all()
    assert (turn.state, turn.answer) == ("failed", "")
    assert not turn.actions.exists() and not DraftProposal.objects.exists()


def test_a_persons_chats_are_in_their_export_and_go_with_their_account(
    client: Client, draft: tuple[Any, Any]
) -> None:
    """The Account page says *everything Code keeps for you*: a private chat is part of it."""
    from code_api.accounts.services import anonymise, export

    opened, ada = draft
    session = AssistantSession.objects.create(draft=opened, owner=ada)
    turn = AssistantTurn.objects.create(
        session=session,
        number=1,
        request_id=uuid.uuid4(),
        user_text="Is this clear?",
        answer="Mostly.",
        job=lifecycle.start("assistant-turn", by=ada),
    )
    AssistantAction.objects.create(
        turn=turn, number=1, target="claim", instruction="Shorten the claim"
    )
    [chat] = export(ada)["assistant"]
    assert chat["draft"] == str(opened.public_id)
    [said] = chat["turns"]
    assert (said["you"], said["assistant"]) == ("Is this clear?", "Mostly.")
    assert said["suggested"] == ["Shorten the claim"]
    anonymise(ada)
    assert not AssistantSession.objects.exists() and not AssistantTurn.objects.exists()
    assert type(opened).objects.filter(pk=opened.pk).exists()  # the draft itself stays
