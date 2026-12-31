"""What an operator sets for this site in the app (settings 1). A ground app: it uses no other."""

from typing import ClassVar

from django.apps import AppConfig

from code_api.mounts import Mount


class InstallationConfig(AppConfig):
    name = "code_api.installation"
    label = "installation"
    routes: ClassVar[tuple[Mount, ...]] = (
        Mount("/studio/settings", "code_api.installation.api.router", writing=False),
    )
    options = ("code_api.installation._site.OPTIONS",)
