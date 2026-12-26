"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig


class LearningConfig(AppConfig):
    name = "code_api.learning"
    label = "learning"
    routes: ClassVar[tuple[tuple[str, str], ...]] = (
        ("/account/evidence", "code_api.learning.api.router"),
    )
    personal = ("code_api.learning.services.Evidence",)
