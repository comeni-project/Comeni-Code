"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig


class JobsConfig(AppConfig):
    name = "code_api.jobs"
    label = "jobs"
    default_auto_field = "django.db.models.BigAutoField"
    beat: ClassVar[dict[str, dict[str, object]]] = {
        # An unfinished model run past its deadline is written stuck (part 9 spec, J4).
        "jobs-mark-stuck": {"task": "code_api.jobs.lifecycle.mark_stuck", "schedule": 60},
        # Finished runs nothing points to go, once a day.
        "jobs-prune": {"task": "code_api.jobs.lifecycle.prune", "schedule": 24 * 60 * 60},
    }
