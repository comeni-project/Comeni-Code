"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig

from code_api.mounts import Mount


class RequestsConfig(AppConfig):
    name = "code_api.requests"
    label = "requests"
    routes: ClassVar[tuple[Mount, ...]] = (
        Mount("/requests", "code_api.requests.api.public", writing=True),
        Mount("/studio/requests", "code_api.requests.api.staff", writing=True),
        Mount("/studio/implementing", "code_api.requests.api.work", writing=True),
        Mount("/studio/skeletons", "code_api.requests.api.skeletons", writing=True),
    )
