"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig


class ReviewConfig(AppConfig):
    name = "code_api.review"
    label = "review"
    routes: ClassVar[tuple[tuple[str, str], ...]] = (
        ("/studio/drafts", "code_api.review.api.router"),
        ("/studio/review", "code_api.review.api.queue_router"),
    )
    draft_parts = ("code_api.review.services.SentBackRequests",)
