"""Studio's background tasks not yet beside their rules (part 10 moves each)."""

import logging

from celery import shared_task

log = logging.getLogger(__name__)


@shared_task(name="code_api.studio.tasks.connect_route", soft_time_limit=90, time_limit=100)
def connect_route(identity: str) -> None:
    from code_api.studio.connecting import generate

    generate(identity)
