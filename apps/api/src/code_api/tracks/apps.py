"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig


class TracksConfig(AppConfig):
    name = "code_api.tracks"
    label = "tracks"
    routes: ClassVar[tuple[tuple[str, str], ...]] = (
        ("/routes/text", "code_api.tracks.api.router"),
        ("/explore", "code_api.tracks.api.public"),
        ("/studio/tracks", "code_api.tracks.api.staff"),
    )
