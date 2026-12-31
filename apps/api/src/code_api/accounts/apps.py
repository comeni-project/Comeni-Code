"""The app's config: what it adds to the API, to beat and to lower apps' hooks (part 10
spec, A3.5). `code_api/api.py` and `celery.py` read these and name no app."""

from typing import ClassVar

from django.apps import AppConfig

from code_api.mounts import Mount


class AccountsConfig(AppConfig):
    name = "code_api.accounts"
    label = "accounts"
    routes: ClassVar[tuple[Mount, ...]] = (
        Mount("", "code_api.accounts.api.router", writing=False),
        Mount("/account", "code_api.accounts.account_api.router", writing=False),
        Mount("/people", "code_api.accounts.people_api.router", writing=False),
    )
    steps = ("code_api.accounts._steps.steps",)
    settings_groups = ("code_api.accounts._github.GROUPS",)
    beat: ClassVar[dict[str, dict[str, object]]] = {
        # Accounts unverified for seven days are deleted, once a day (M8.1 D1).
        "accounts-prune-unverified": {
            "task": "code_api.accounts.account.prune_unverified",
            "schedule": 24 * 60 * 60,
        },
        # Expired sessions are deleted, once a day.
        "accounts-clear-sessions": {
            "task": "code_api.accounts.account.clear_sessions",
            "schedule": 24 * 60 * 60,
        },
    }

    def ready(self) -> None:
        from code_api.accounts import signals  # noqa: F401 — connects the receivers
