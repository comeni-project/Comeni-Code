"""Route text is optional, exact-keyed and invalidated by its claim snapshot."""

import json
from datetime import timedelta
from typing import Any

import pytest
import reindexed
from django.utils import timezone
from places import SALMON
from runs import ran, stored

from code_api.ai import gateway
from code_api.ai.gateway import Completion
from code_api.ai.models import Connection, SiteSetting
from code_api.content.index import rebuild_index
from code_api.jobs.models import Job
from code_api.tracks import _connecting as connecting
from code_api.tracks.api import out
from code_api.tracks.models import RouteBundle

pytestmark = pytest.mark.django_db


@pytest.fixture
def indexed(settings: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    settings.CODE_AI_MODEL = None
    settings.CODE_AI_API_KEY = None
    settings.CODE_AI_BASE_URL = None
    rebuild_index(SALMON)
    monkeypatch.setattr(connecting, "enqueue", lambda identity: None)


def test_same_route_shares_one_bundle_and_refusal_keeps_route_usable(indexed: None) -> None:
    first = connecting.request(["dna-and-genes"])
    assert connecting.request(["dna-and-genes"]).pk == first.pk
    connecting.generate(str(first.public_id))
    first.refresh_from_db()
    assert first.state == "refused" and first.code == "CA0400"
    assert all(not item.text for item in first.connecting_texts.all())


def test_unknown_or_duplicate_text_keys_refuse_the_entire_reply(
    indexed: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    connection = Connection.objects.create(
        name="Local", kind="self-hosted", endpoint="http://local/v1"
    )
    SiteSetting.objects.create(
        site="default", same_as_default=False, connection=connection, model="openai/test"
    )
    monkeypatch.setattr(
        gateway,
        "transport",
        lambda route, messages: Completion(
            json.dumps({"texts": [{"key": "invented", "text": "Wrong target."}]}), 1, 1, None
        ),
    )
    bundle = connecting.request(["dna-and-genes"])
    connecting.generate(str(bundle.public_id))
    bundle.refresh_from_db()
    assert bundle.state == "refused" and bundle.code == "CA0602"
    assert all(not item.text for item in bundle.connecting_texts.all())


def test_claim_changes_flag_old_text_and_create_a_fresh_bundle(indexed: None) -> None:
    bundle = connecting.request(["dna-and-genes"])
    bundle.connecting_texts.update(text="Old explanation.", state="approved")
    reindexed.changed("dna-and-genes", claim="A changed claim.")
    assert not connecting.current(bundle)
    assert out(bundle, *connecting.woven([bundle])).state == "flagged"
    assert all(item.text == "" for item in out(bundle, *connecting.woven([bundle])).texts)
    assert connecting.request(["dna-and-genes"]).pk != bundle.pk


def test_a_successful_worker_runs_once_and_marks_every_text_unreviewed(
    indexed: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = Connection.objects.create(
        name="Local", kind="self-hosted", endpoint="http://local/v1"
    )
    SiteSetting.objects.create(
        site="default", same_as_default=False, connection=connection, model="openai/test"
    )
    calls = []

    def answer(route: Any, messages: Any) -> Completion:
        calls.append(messages)
        contexts = json.loads(messages[-1]["content"])
        return Completion(
            json.dumps(
                {
                    "texts": [
                        {"key": item["key"], "text": "Connect this claim to the goal."}
                        for item in contexts
                    ]
                }
            ),
            1,
            1,
            None,
        )

    monkeypatch.setattr(gateway, "transport", answer)
    bundle = connecting.request(["dna-and-genes"])
    connecting.generate(str(bundle.public_id))
    connecting.generate(str(bundle.public_id))
    bundle.refresh_from_db()
    assert bundle.state == "ready" and len(calls) == 1
    assert all(item.state == "ready" for item in bundle.connecting_texts.all())
    # Its one call is the job's, with no person: connecting text holds no learner (part 9, J3).
    [call] = bundle.job.calls.all()
    assert call.user_id is None


def test_the_models_texts_are_flagged_as_an_edit_would_be(
    indexed: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # #593: generated text had only the link flag; edits run every flag.
    connection = Connection.objects.create(
        name="Local", kind="self-hosted", endpoint="http://local/v1"
    )
    SiteSetting.objects.create(
        site="default", same_as_default=False, connection=connection, model="openai/test"
    )

    def answer(route: Any, messages: Any) -> Completion:
        contexts = json.loads(messages[-1]["content"])
        texts = [{"key": item["key"], "text": "Too short."} for item in contexts]
        return Completion(json.dumps({"texts": texts}), 1, 1, None)

    monkeypatch.setattr(gateway, "transport", answer)
    bundle = connecting.request(["dna-and-genes"])
    connecting.generate(str(bundle.public_id))
    assert all("Very short connecting text" in item.flags for item in bundle.connecting_texts.all())


def ago(minutes: int) -> Any:
    return timezone.now() - timedelta(minutes=minutes)


def test_a_refused_bundle_is_asked_again_after_a_wait_and_at_once_on_refresh(
    indexed: None, monkeypatch: pytest.MonkeyPatch, django_capture_on_commit_callbacks: Any
) -> None:
    sent: list[str] = []
    monkeypatch.setattr(connecting, "enqueue", sent.append)
    with django_capture_on_commit_callbacks(execute=True):
        bundle = connecting.request(["dna-and-genes"])
    connecting.generate(str(bundle.public_id))
    assert RouteBundle.objects.get(pk=bundle.pk).state == "refused" and len(sent) == 1
    with django_capture_on_commit_callbacks(execute=True):
        again = connecting.request(["dna-and-genes"])
    assert again.pk == bundle.pk and again.state == "refused" and len(sent) == 1
    ran(bundle.job_id, created_at=ago(16))
    with django_capture_on_commit_callbacks(execute=True):
        later = connecting.request(["dna-and-genes"])
    assert later.pk == bundle.pk and later.state == "queued" and later.code == ""
    assert len(sent) == 2
    connecting.generate(str(bundle.public_id))
    with django_capture_on_commit_callbacks(execute=True):
        refreshed = connecting.request(["dna-and-genes"], retry=True)
    assert refreshed.state == "queued" and len(sent) == 3


def test_a_stuck_bundle_reads_as_failed_and_the_read_writes_nothing(indexed: None) -> None:
    bundle = connecting.request(["dna-and-genes"])
    # Part 9 spec, J4: past its job's deadline, queued or running, it reads failed, writing nothing.
    ran(bundle.job_id, stuck=True)
    bundle.refresh_from_db()
    assert out(bundle, *connecting.woven([bundle])).state == "failed"
    assert stored(bundle.job_id) == "queued"
    ran(bundle.job_id, Job.State.RUNNING, stuck=True)
    bundle.refresh_from_db()
    assert out(bundle, *connecting.woven([bundle])).state == "failed"
    assert stored(bundle.job_id) == "running"


def test_a_stuck_bundle_is_asked_again_after_the_wait(
    indexed: None, monkeypatch: pytest.MonkeyPatch, django_capture_on_commit_callbacks: Any
) -> None:
    sent: list[str] = []
    monkeypatch.setattr(connecting, "enqueue", sent.append)
    bundle = connecting.request(["dna-and-genes"])
    ran(bundle.job_id, stuck=True, created_at=ago(16))
    with django_capture_on_commit_callbacks(execute=True):
        again = connecting.request(["dna-and-genes"])
    # A retry is a new job, its attempt counted; the stuck one is kept (Review Focus 3).
    assert again.state == "queued" and again.job.created_at > ago(1)
    assert (again.job.attempt, again.job_id != bundle.job_id) == (2, True)
    assert Job.objects.filter(pk=bundle.job_id).exists() and sent == [str(bundle.public_id)]


def test_a_bundle_is_keyed_on_goals_alone_and_holds_no_learner_state(
    indexed: None, client: Any
) -> None:
    first = client.post(
        "/api/routes/text", data=json.dumps({"goals": ["salmon"]}), content_type="application/json"
    )
    again = client.post(
        "/api/routes/text", data=json.dumps({"goals": ["salmon"]}), content_type="application/json"
    )
    assert first.status_code == 200 and first.json()["public_id"] == again.json()["public_id"]
    assert "known" not in first.json()
    assert "known" not in RouteBundle.objects.get().snapshot
    refused = client.post(
        "/api/routes/text",
        data=json.dumps({"goals": ["salmon"], "known": ["dna-and-genes"]}),
        content_type="application/json",
    )
    assert refused.status_code == 422
    assert RouteBundle.objects.count() == 1
