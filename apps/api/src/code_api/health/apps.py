"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig

from code_api.health.heartbeat import HEARTBEAT_INTERVAL_SECONDS
from code_api.mounts import Mount


class HealthConfig(AppConfig):
    name = "code_api.health"
    label = "health"
    routes: ClassVar[tuple[Mount, ...]] = (
        Mount("/health", "code_api.health.api.router", writing=False),
    )
    beat: ClassVar[dict[str, dict[str, object]]] = {
        # The worker's heartbeat, which /api/health reads (part 4).
        "health-heartbeat": {
            "task": "code_api.health.heartbeat.heartbeat",
            "schedule": HEARTBEAT_INTERVAL_SECONDS,
        },
    }
