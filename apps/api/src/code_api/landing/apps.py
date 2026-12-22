from django.apps import AppConfig


class LandingConfig(AppConfig):
    name = "code_api.landing"
    label = "landing"
    draft_parts = ("code_api.landing.services.LiveLanding",)
