"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig


class AssistConfig(AppConfig):
    name = "code_api.assist"
    label = "assist"
    routes: ClassVar[tuple[tuple[str, str], ...]] = (
        ("/studio/drafts", "code_api.assist.api.router"),
        ("/studio/assistant", "code_api.assist.api.assistant"),
    )
    personal = ("code_api.assist._personal.Chats",)
