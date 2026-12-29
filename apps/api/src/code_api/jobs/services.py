"""Every model run is a job: one state machine, one stuck rule (part 9). Other apps use only the
names in `__all__`. A job is claimed through `ai.services.claim`, which knows how long a run may
take."""

from code_api.jobs.kinds import KINDS, MINUTES, Kind, kind
from code_api.jobs.lifecycle import (
    ENDINGS,
    UNFINISHED,
    WORDS,
    JobWord,
    cancel,
    claim,
    fail_unclaimed,
    finish,
    finish_if_running,
    going,
    mark_stuck,
    prune,
    said,
    send,
    start,
    state_now,
    word,
)
from code_api.jobs.models import Job

__all__ = [
    "ENDINGS",
    "KINDS",
    "MINUTES",
    "UNFINISHED",
    "WORDS",
    "JobWord",
    "Job",
    "Kind",
    "cancel",
    "claim",
    "fail_unclaimed",
    "finish",
    "finish_if_running",
    "going",
    "kind",
    "mark_stuck",
    "prune",
    "said",
    "send",
    "start",
    "state_now",
    "word",
]
