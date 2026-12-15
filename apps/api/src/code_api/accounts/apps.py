from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "code_api.accounts"
    label = "accounts"

    def ready(self) -> None:
        from code_api.accounts import signals  # noqa: F401 — connects the receivers
