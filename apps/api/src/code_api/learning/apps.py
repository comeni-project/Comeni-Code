from django.apps import AppConfig


class LearningConfig(AppConfig):
    name = "code_api.learning"
    label = "learning"
    personal = ("code_api.learning.services.Evidence",)
