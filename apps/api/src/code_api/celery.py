"""The Celery app. Worker: `celery -A code_api worker`; beat: `celery -A code_api beat`.

A worker task is declared beside the rule it runs, and each app's `services` imports it, so
autodiscovery looks there; each app names its beat entries in its `AppConfig` (`beat`). This module
names no app (part 10 spec, A3.4, A3.5).
"""

import os
from typing import Any

from celery import Celery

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


@app.on_after_finalize.connect
def _schedule(sender: Celery, **_: Any) -> None:
    sender.conf.beat_schedule = beat()
