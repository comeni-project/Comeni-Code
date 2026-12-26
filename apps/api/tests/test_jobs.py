"""One job record, one state machine, one stuck rule (part 9 spec, J4). Needs Compose's Postgres."""

from datetime import timedelta
from typing import Any

import pytest
from cryptography.fernet import Fernet
from django.utils import timezone

from code_api.ai import gateway
from code_api.ai.gateway import Completion
from code_api.ai.models import AICall, Connection, SiteSetting
from code_api.ai.resolve import Route
from code_api.ai.sites import SITES
from code_api.jobs import lifecycle
from code_api.jobs.kinds import KINDS
from code_api.jobs.models import Job

pytestmark = pytest.mark.django_db

KIND = "ai-drafting"


def past(job: Job) -> Job:
    Job.objects.filter(pk=job.pk).update(deadline_at=timezone.now() - timedelta(seconds=1))
    job.refresh_from_db()
    return job


def test_a_job_starts_queued_with_a_deadline_for_a_worker() -> None:
    job = lifecycle.start(KIND, by=None)
    assert job.state == Job.State.QUEUED and job.attempt == 1
    assert job.deadline_at is not None and job.deadline_at > timezone.now()


def test_a_worker_claims_it_once() -> None:
    job = lifecycle.start(KIND, by=None)
    assert lifecycle.claim(job) is True
    job.refresh_from_db()
    assert job.state == Job.State.RUNNING and job.started_at is not None
    assert lifecycle.claim(job) is False


@pytest.mark.parametrize("ending", [Job.State.SUCCEEDED, Job.State.REFUSED, Job.State.FAILED])
def test_a_running_job_finishes(ending: Job.State) -> None:
    job = lifecycle.start(KIND, by=None)
    lifecycle.claim(job)
    lifecycle.finish(job, ending, code="CA0500", detail="said")
    job.refresh_from_db()
    assert (job.state, job.code, job.detail) == (ending, "CA0500", "said")
    assert job.finished_at is not None


def test_only_a_running_job_finishes() -> None:
    job = lifecycle.start(KIND, by=None)
    with pytest.raises(ValueError):
        lifecycle.finish(job, Job.State.SUCCEEDED)
    with pytest.raises(ValueError):
        lifecycle.finish(job, Job.State.STUCK)


def test_a_cancelled_job_is_never_run() -> None:
    job = lifecycle.start(KIND, by=None)
    assert lifecycle.cancel(job) is True
    assert lifecycle.claim(job) is False
    job.refresh_from_db()
    assert job.state == Job.State.CANCELLED
    assert lifecycle.cancel(job) is False


def test_a_running_job_can_be_cancelled_and_its_answer_is_then_dropped() -> None:
    job = lifecycle.start(KIND, by=None)
    lifecycle.claim(job)
    assert lifecycle.cancel(job) is True
    assert lifecycle.finish_if_running(job, Job.State.SUCCEEDED) is False
    job.refresh_from_db()
    assert job.state == Job.State.CANCELLED


@pytest.mark.parametrize("claimed", [False, True])
def test_an_unfinished_job_past_its_deadline_is_stuck_on_read_and_then_written(
    claimed: bool,
) -> None:
    job = lifecycle.start(KIND, by=None)
    if claimed:
        lifecycle.claim(job)
    job = past(job)
    assert lifecycle.state_now(job) == Job.State.STUCK
    assert Job.objects.get(pk=job.pk).state != Job.State.STUCK  # a read never writes
    assert lifecycle.mark_stuck() == 1
    assert Job.objects.get(pk=job.pk).state == Job.State.STUCK
    assert lifecycle.claim(job) is False


def test_a_finished_job_is_never_stuck() -> None:
    job = lifecycle.start(KIND, by=None)
    lifecycle.claim(job)
    lifecycle.finish(job, Job.State.SUCCEEDED)
    job = past(job)
    assert lifecycle.state_now(job) == Job.State.SUCCEEDED
    assert lifecycle.mark_stuck() == 0


def test_prune_deletes_old_jobs_nothing_points_to_and_keeps_their_calls() -> None:
    old, recent = lifecycle.start(KIND, by=None), lifecycle.start(KIND, by=None)
    Job.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=40))
    assert lifecycle.prune(days=30) == 1
    assert list(Job.objects.values_list("pk", flat=True)) == [recent.pk]


def test_every_kind_names_a_declared_site() -> None:
    sites = {site.key for site in SITES}
    assert KINDS and all(kind.site in sites for kind in KINDS.values())


def test_a_call_made_for_a_job_is_recorded_with_it(
    monkeypatch: pytest.MonkeyPatch, settings: Any
) -> None:
    settings.CODE_AI_MODEL = None
    settings.CODE_SETTINGS_KEY = Fernet.generate_key().decode()
    connection = Connection.objects.create(
        name="Local", kind="self-hosted", endpoint="http://ollama:11434", models_listed=["m"]
    )
    SiteSetting.objects.create(
        site="default", same_as_default=False, connection=connection, model="ollama_chat/m"
    )

    def fake(route: Route, messages: list[dict[str, str]]) -> Completion:
        return Completion(text="ok", tokens_in=1, tokens_out=1, cost=None)

    monkeypatch.setattr(gateway, "transport", fake)
    job = lifecycle.start(KIND, by=None)
    ask = [{"role": "user", "content": "hi"}]
    gateway.call("page-drafting", ask, by=None, prompt_id="p@1", job=job)
    assert AICall.objects.get().job == job


def test_a_late_answer_never_brings_back_a_job_past_its_deadline() -> None:
    """The final review: between the deadline and the next mark_stuck, a job reads stuck; an
    answer arriving then is dropped, so the word never flips back."""
    job = lifecycle.start(KIND, by=None)
    lifecycle.claim(job)
    job = past(job)
    assert lifecycle.finish_if_running(job, Job.State.SUCCEEDED) is False
    job.refresh_from_db()
    assert lifecycle.state_now(job) == Job.State.STUCK


def test_a_run_may_take_as_long_as_its_site_lets_its_calls_take() -> None:
    """#583: an operator's longer timeout for a site is not cut short by the kind's bound."""
    connection = Connection.objects.create(
        name="Local", kind="self-hosted", endpoint="http://local/v1"
    )
    SiteSetting.objects.create(
        site="skeleton-drafting",
        same_as_default=False,
        connection=connection,
        model="openai/test",
        timeout=600,
    )
    job = lifecycle.start("skeleton", by=None)
    lifecycle.claim(job)
    assert job.started_at is not None
    # Two calls (the drafter and the judge), each within ten minutes.
    assert job.deadline_at - job.started_at >= timedelta(seconds=1200)


def test_every_foreign_key_to_a_job_names_its_way_back() -> None:
    """#583: prune finds the subjects that hold a job through their reverse relations; one hidden
    (`related_name="+"`) would make it delete nothing and raise instead."""
    from django.apps import apps
    from django.db.models import ForeignKey

    pointing = [
        field
        for model in apps.get_models()
        for field in model._meta.get_fields()
        if isinstance(field, ForeignKey) and field.related_model is Job
    ]
    assert pointing
    hidden = [
        f"{field.model.__name__}.{field.name}" for field in pointing if field.remote_field.hidden
    ]
    assert hidden == []
