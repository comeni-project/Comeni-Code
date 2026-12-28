"""The gateway: one way to a model, its connections and its declared call sites (W9, invariant 7).
No features: those are their apps'. Other apps use only the names in `__all__`."""

from datetime import timedelta

from code_api.ai.evaluation import RUBRICS, EvaluationAnswer, PartScore, Rubric
from code_api.ai.evaluation import checked as checked_score
from code_api.ai.evaluation import messages as evaluation_messages
from code_api.ai.gateway import DEFAULT_TIMEOUT, Completion, call, call_settings, time_for
from code_api.ai.models import AICall, Connection, SiteSetting
from code_api.ai.prompting import NoSuchPrompt, Prompt, prompt
from code_api.ai.resolve import Refused, Route, ai_configured, resolve
from code_api.ai.sites import SITES, site
from code_api.jobs import services as jobs
from code_api.jobs.services import Job

__all__ = [
    "DEFAULT_TIMEOUT",
    "RUBRICS",
    "SITES",
    "AICall",
    "Completion",
    "Connection",
    "EvaluationAnswer",
    "NoSuchPrompt",
    "PartScore",
    "Prompt",
    "Refused",
    "Route",
    "Rubric",
    "SiteSetting",
    "ai_configured",
    "call",
    "call_of",
    "call_settings",
    "checked_score",
    "claim",
    "evaluation_messages",
    "prompt",
    "resolve",
    "setting_of",
    "site",
    "time_for",
]


def claim(job: Job, *, calls: int | None = None, key: str | None = None) -> bool:
    """The one way a model run is claimed (part 10 spec, A3): its bound is its kind's, or longer
    when the site's timeout lets each of its calls take longer. A drafting run says how many calls
    it makes (`calls`) and which site it asks (`key`); every other run takes its kind's."""
    declared = jobs.kind(job.kind)
    made = time_for(key or declared.site, calls or declared.calls)
    return jobs.claim(job, runs=max(declared.runs, made, timedelta()))


def call_of(key: int) -> AICall:
    """A recorded call, by its key: one the caller was handed back by `call`."""
    return AICall.objects.get(pk=key)


def setting_of(key: str) -> SiteSetting | None:
    """A site's settings, or None while it has the defaults."""
    return SiteSetting.objects.filter(site=key).first()
