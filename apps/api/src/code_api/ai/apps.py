"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig

from code_api.mounts import Mount


class AiConfig(AppConfig):
    name = "code_api.ai"
    label = "ai"
    steps = ("code_api.ai._steps.steps",)
    routes: ClassVar[tuple[Mount, ...]] = (
        Mount("/studio/ai", "code_api.ai.api.router", writing=False),
    )
