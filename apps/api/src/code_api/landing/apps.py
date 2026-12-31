"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig

from code_api.mounts import Mount

# Seconds between looks at open and failed landings' pull requests (M4L.4).
WATCH_LANDINGS_SECONDS = 120
# Seconds between looks at the content repository's main (M4F.4).
FOLLOW_SECONDS = 300


class LandingConfig(AppConfig):
    name = "code_api.landing"
    label = "landing"
    routes: ClassVar[tuple[Mount, ...]] = (
        Mount("/studio/landings", "code_api.landing.api.router", writing=True),
        Mount("/studio/index", "code_api.landing.api.index_router", writing=True),
        Mount("/studio/github", "code_api.landing.api.github_router", writing=False),
    )
    beat: ClassVar[dict[str, dict[str, object]]] = {
        # Open and failed landings' pull requests, looked at (M4L.4).
        "studio-watch-landings": {
            "task": "code_api.landing._batch.watch_landings",
            "schedule": WATCH_LANDINGS_SECONDS,
        },
        # The content repository's main, followed (M4F.4).
        "studio-follow-main": {
            "task": "code_api.landing._follow.follow_main",
            "schedule": FOLLOW_SECONDS,
        },
    }
    # A round when the worker starts, so an upgrade shows its content without waiting for beat.
    at_start: ClassVar[tuple[str, ...]] = ("code_api.landing._follow.follow_main",)
    settings_groups = ("code_api.landing._lessons.GROUPS",)
    steps = ("code_api.landing._lessons.steps",)
    notices = ("code_api.landing._packages.notices",)
    draft_parts = ("code_api.landing.services.LiveLanding",)
