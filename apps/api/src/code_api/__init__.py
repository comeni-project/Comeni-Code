"""Comeni Code's Django project (architecture spec R2)."""

# First of all: the codec closes the content classes before any schema is built from them (#579).
from code_api import codec  # noqa: F401  # isort: skip
from code_api.celery import app as celery_app

__all__ = ["celery_app"]
