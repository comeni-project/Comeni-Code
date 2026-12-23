"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig


class DraftsConfig(AppConfig):
    name = "code_api.drafts"
    label = "drafts"
    routes: ClassVar[tuple[tuple[str, str], ...]] = (
        ("/studio/drafts", "code_api.drafts.api.router"),
    )
