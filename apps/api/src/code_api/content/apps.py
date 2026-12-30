"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig

from code_api.mounts import Mount


class ContentConfig(AppConfig):
    name = "code_api.content"
    label = "content"
    routes: ClassVar[tuple[Mount, ...]] = (
        Mount("/nodes", "code_api.content.api.router", writing=False),
        Mount("/exam", "code_api.content.api.pools", writing=False),
        Mount("/routes", "code_api.content.api.routes.router", writing=False),
        Mount("/search", "code_api.content.api.search.router", writing=False),
        Mount("/topics", "code_api.content.api.search.topics_router", writing=False),
        Mount("/goals", "code_api.content.api.goals.router", writing=False),
        Mount("/studio/problem-kits", "code_api.content.api.kits.router", writing=True),
        Mount("/studio/question-kits", "code_api.content.api.kits.questions", writing=True),
        Mount("/studio/figure-kits", "code_api.content.api.kits.figures", writing=True),
    )
