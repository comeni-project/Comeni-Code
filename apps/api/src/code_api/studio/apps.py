from django.apps import AppConfig


class StudioConfig(AppConfig):
    name = "code_api.studio"
    label = "studio"
    draft_parts = ("code_api.studio.parts.Landing", "code_api.studio.parts.Requests")
