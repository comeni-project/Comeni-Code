"""The Celery app. Worker: `celery -A code_api worker`; beat: `celery -A code_api beat`.

A worker task is declared beside the rule it runs, and each app's `services` imports it, so
autodiscovery looks there; each app names its beat entries in its `AppConfig` (`beat`), and what
runs when a worker starts (`at_start`). This module names no app (part 10 spec, A3.4, A3.5).
"""

import os
from typing import Any

from celery import Celery
from celery.signals import worker_ready

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "code_api.config.settings")

app = Celery("code_api")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks(related_name="services")


def beat() -> dict[str, dict[str, object]]:
    """Every installed app's beat entries."""
    from django.apps import apps  # read once Django is set up, which the fixup does first

    return {
        name: entry
        for config in apps.get_app_configs()
        for name, entry in getattr(config, "beat", {}).items()
    }


def at_start() -> list[str]:
    """Every installed app's tasks for a worker that has just started."""
    from django.apps import apps

    return [name for config in apps.get_app_configs() for name in getattr(config, "at_start", ())]


@worker_ready.connect
def _start(**_: Any) -> None:
    for name in at_start():
        app.send_task(name)


@app.on_after_finalize.connect
def _schedule(sender: Celery, **_: Any) -> None:
    sender.conf.beat_schedule = beat()
