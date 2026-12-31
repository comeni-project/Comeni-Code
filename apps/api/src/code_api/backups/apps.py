"""The app's config (part 10 spec, A3.5)."""

from typing import ClassVar

from django.apps import AppConfig


class BackupsConfig(AppConfig):
    name = "code_api.backups"
    label = "backups"
    default_auto_field = "django.db.models.BigAutoField"
    beat: ClassVar[dict[str, dict[str, object]]] = {
        "backups-hourly": {"task": "code_api.backups._copies.hourly", "schedule": 60 * 60},
    }
    at_start: ClassVar[tuple[str, ...]] = ("code_api.backups._copies.hourly",)
    steps = ("code_api.backups._notices.steps",)
    notices = ("code_api.backups._notices.notices",)
