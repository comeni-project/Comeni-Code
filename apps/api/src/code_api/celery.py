"""The Celery app. Worker: `celery -A code_api worker`; beat: `celery -A code_api beat`.

A worker task is declared beside the rule it runs, and each app's `services` imports it, so
autodiscovery looks there; each app names its beat entries in its `AppConfig` (`beat`), and what
runs when a worker starts (`at_start`). This module names no app (part 10 spec, A3.4, A3.5).
"""

import os
from typing import TYPE_CHECKING, Any

from celery import Celery, Task
from celery.signals import worker_ready

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "code_api.config.settings")

if TYPE_CHECKING:
    _Task = Task[Any, Any]
else:
    _Task = Task  # it takes no parameters when it runs


class SiteTask(_Task):
    """A closed site sends nothing (self-hosting part 8, B8): its tasks end before they begin, those
    left in the queue too. An app's `while_closed` names one that only says the worker is alive."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        from code_api import site  # settings are read once Celery has its own

        if site.closed() and self.name not in named("while_closed"):
            return None
        return super().__call__(*args, **kwargs)


app: Celery[Any] = Celery("code_api", task_cls=SiteTask)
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


def named(kind: str) -> list[str]:
    """The tasks every installed app names under `kind`."""
    from django.apps import apps

    return [name for config in apps.get_app_configs() for name in getattr(config, kind, ())]


def at_start() -> list[str]:
    """Those a worker runs when it has just started."""
    return named("at_start")


@worker_ready.connect
def _start(**_: Any) -> None:
    for name in at_start():
        app.send_task(name)


@app.on_after_finalize.connect
def _schedule(sender: Celery, **_: Any) -> None:
    sender.conf.beat_schedule = beat()
