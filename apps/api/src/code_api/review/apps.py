from django.apps import AppConfig


class ReviewConfig(AppConfig):
    name = "code_api.review"
    label = "review"
    draft_parts = ("code_api.review.services.SentBackRequests",)
