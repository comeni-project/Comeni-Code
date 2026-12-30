"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig

from code_api.mounts import Mount


class DraftsConfig(AppConfig):
    name = "code_api.drafts"
    label = "drafts"
    routes: ClassVar[tuple[Mount, ...]] = (
        Mount("/studio/drafts", "code_api.drafts.api.router", writing=True),
    )
