"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig


class ContentConfig(AppConfig):
    name = "code_api.content"
    label = "content"
    routes: ClassVar[tuple[tuple[str, str], ...]] = (
        ("/nodes", "code_api.content.api.router"),
        ("/exam", "code_api.content.api.pools"),
        ("/routes", "code_api.content.api.routes.router"),
        ("/search", "code_api.content.api.search.router"),
        ("/topics", "code_api.content.api.search.topics_router"),
        ("/goals", "code_api.content.api.goals.router"),
        ("/studio/problem-kits", "code_api.content.api.kits.router"),
        ("/studio/question-kits", "code_api.content.api.kits.questions"),
        ("/studio/figure-kits", "code_api.content.api.kits.figures"),
    )
