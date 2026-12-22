"""A test's hand on a model run (part 9 spec, J4): a subject's job set to a state, or past its
deadline, as a worker or the clock would leave it."""

from datetime import timedelta
from typing import Any

from django.utils import timezone

from code_api.jobs.models import Job


def ran(job_id: int, state: Job.State | None = None, *, stuck: bool = False, **fields: Any) -> None:
    """The job `job_id` in `state`; `stuck`: past its deadline (read stuck while unfinished)."""
    changed: dict[str, Any] = dict(fields)
    if state is not None:
        changed["state"] = state
    if stuck:
        changed["deadline_at"] = timezone.now() - timedelta(seconds=1)
    Job.objects.filter(pk=job_id).update(**changed)


def stored(job_id: int) -> str:
    """The job's state as written: what a read must leave alone."""
    return Job.objects.get(pk=job_id).state
