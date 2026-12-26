"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig


class RequestsConfig(AppConfig):
    name = "code_api.requests"
    label = "requests"
    routes: ClassVar[tuple[tuple[str, str], ...]] = (
        ("/requests", "code_api.requests.api.public"),
        ("/studio/requests", "code_api.requests.api.staff"),
        ("/studio/implementing", "code_api.requests.api.work"),
        ("/studio/skeletons", "code_api.requests.api.skeletons"),
    )
