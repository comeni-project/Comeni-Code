"""The one state machine and the one rule for stuck (part 9 spec, J4).

queued → running → succeeded | refused | failed; queued or running → cancelled; and stuck, which
is no transition anyone makes: an unfinished job past its deadline *is* stuck. Reads say so at once
(`state_now`, which never writes); `mark_stuck`, a beat task, writes it within a minute. A job that
is not queued is never claimed, so a cancelled or stuck job is never run, and a job that is not
running never finishes, so a late answer for a cancelled or stuck job is dropped.
"""

from collections.abc import Callable
from datetime import timedelta
from typing import Literal

from celery import shared_task
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from code_api.accounts.services import User
from code_api.jobs.kinds import kind as kind_of
from code_api.jobs.models import Job

UNFINISHED = (Job.State.QUEUED, Job.State.RUNNING)
ENDINGS = (Job.State.SUCCEEDED, Job.State.REFUSED, Job.State.FAILED)


def start(kind: str, *, by: User | None, attempt: int = 1) -> Job:
    """A job asked for: queued, with the time a worker has to take it."""
    now = timezone.now()
    return Job.objects.create(
        kind=kind,
        requested_by=by,
        attempt=attempt,
        created_at=now,
        deadline_at=now + kind_of(kind).waits,
    )


def claim(job: Job, *, runs: timedelta) -> bool:
    """Queued to running, once, under the row's lock; False if it was not queued or is stuck.
    `runs`: how long this run may take, which the gateway knows (`ai.services.claim`)."""
    with transaction.atomic():
        held = Job.objects.select_for_update().get(pk=job.pk)
        if state_now(held) != Job.State.QUEUED:
            return False
        now = timezone.now()
        held.state, held.started_at = Job.State.RUNNING, now
        held.deadline_at = now + runs
        held.save(update_fields=["state", "started_at", "deadline_at"])
    job.refresh_from_db()
    return True


def finish_if_running(job: Job, state: Job.State, code: str = "", detail: str = "") -> bool:
    """Running to an ending; False, and nothing written, when it is not running any more (cancelled,
    or stuck past its deadline)."""
    if state not in ENDINGS:
        raise ValueError(f"a job finishes {', '.join(ENDINGS)}, not {state}")
    with transaction.atomic():
        held = Job.objects.select_for_update().get(pk=job.pk)
        # Past its deadline it is stuck, as reads already say, whether or not the beat wrote it.
        if state_now(held) != Job.State.RUNNING:
            return False
        held.state, held.code, held.detail = state, code, detail
        held.finished_at = timezone.now()
        held.save(update_fields=["state", "code", "detail", "finished_at"])
    job.refresh_from_db()
    return True


def finish(job: Job, state: Job.State, code: str = "", detail: str = "") -> None:
    """Running to an ending; a job that is not running is an error of its caller."""
    if not finish_if_running(job, state, code, detail) and job.state not in (
        Job.State.CANCELLED,
        Job.State.STUCK,
    ):
        raise ValueError(f"{job} is not running")


def fail_unclaimed(job: Job, code: str, detail: str) -> None:
    """A job that could not be handed to a worker (the queue refused it): failed while queued."""
    Job.objects.filter(pk=job.pk, state=Job.State.QUEUED).update(
        state=Job.State.FAILED, code=code, detail=detail, finished_at=timezone.now()
    )
    job.refresh_from_db()


def send(job: Job, queue: Callable[[], object]) -> None:
    """Hand a job's run to a worker once the transaction that made it commits (AI kinds spec, A3);
    a queue that refuses fails it unclaimed with its kind's words, and the caller's work stands."""

    def handed() -> None:
        try:
            queue()
        except Exception:  # noqa: BLE001 — the broker's failure is the job's, not the request's
            fail_unclaimed(job, *kind_of(job.kind).unqueued)

    transaction.on_commit(handed)


def cancel(job: Job) -> bool:
    """A person stops it, queued or running; False when it had already finished."""
    done = Job.objects.filter(pk=job.pk, state__in=UNFINISHED).update(
        state=Job.State.CANCELLED, finished_at=timezone.now()
    )
    job.refresh_from_db()
    return done == 1


def state_now(job: Job) -> Job.State:
    """The job's state as of now: stuck when unfinished past its deadline. Never writes."""
    if job.state in UNFINISHED and job.deadline_at < timezone.now():
        return Job.State.STUCK
    return Job.State(job.state)


def going(through: str = "") -> Q:
    """The one stuck rule as a query: unfinished and within its deadline. `through` is the path to
    the job from the rows asked for (`"job"` from a subject)."""
    at = f"{through}__" if through else ""
    return Q(**{f"{at}state__in": UNFINISHED, f"{at}deadline_at__gte": timezone.now()})


@shared_task(name="code_api.jobs.lifecycle.mark_stuck")
def mark_stuck() -> int:
    """Writes stuck for every unfinished job past its deadline; the beat runs it every minute."""
    now = timezone.now()
    return Job.objects.filter(state__in=UNFINISHED, deadline_at__lt=now).update(
        state=Job.State.STUCK, finished_at=now
    )


@shared_task(name="code_api.jobs.lifecycle.prune")
def prune(days: int = 30) -> int:
    """Deletes jobs older than `days` that no subject points to: superseded attempts. A call keeps
    its record (`AICall.job` is set null), so what a run cost is never lost."""
    keeps = [
        relation.name
        for relation in Job._meta.related_objects
        if relation.related_model._meta.label != "ai.AICall"
    ]
    old = Job.objects.filter(created_at__lt=timezone.now() - timedelta(days=days))
    for name in keeps:
        old = old.filter(**{f"{name}__isnull": True})
    deleted, _ = old.delete()
    return deleted


# How Studio words a run (unchanged by part 9): a succeeded run is ready, and a run that did not end
# by itself (stuck or cancelled) has failed.
# A run's state as Studio says it (a stuck or cancelled run reads as failed).
JobWord = Literal["queued", "running", "ready", "refused", "failed"]
WORDS: dict[str, JobWord] = {
    Job.State.QUEUED: "queued",
    Job.State.RUNNING: "running",
    Job.State.SUCCEEDED: "ready",
    Job.State.REFUSED: "refused",
    Job.State.FAILED: "failed",
    Job.State.STUCK: "failed",
    Job.State.CANCELLED: "failed",
}


def word(job: Job) -> JobWord:
    """The run's state in Studio's words, as of now."""
    return WORDS[state_now(job)]


def said(job: Job) -> tuple[str, str]:
    """The run's code and sentence: its kind's when it is stuck, else what it finished with."""
    if state_now(job) == Job.State.STUCK:
        return kind_of(job.kind).interrupted
    return job.code, job.detail
