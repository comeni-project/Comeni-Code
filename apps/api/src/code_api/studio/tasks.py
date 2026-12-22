"""Studio's background tasks not yet beside their rules (part 10 moves each)."""

import logging

from celery import shared_task

log = logging.getLogger(__name__)


@shared_task(name="code_api.studio.tasks.draft_with_ai")
def draft_with_ai(public_id: str) -> None:
    from code_api.studio.ai_drafting import run

    run(public_id)


@shared_task(name="code_api.studio.tasks.connect_route", soft_time_limit=90, time_limit=100)
def connect_route(identity: str) -> None:
    from code_api.studio.connecting import generate

    generate(identity)


@shared_task(name="code_api.studio.tasks.draft_skeleton", soft_time_limit=290, time_limit=300)
def draft_skeleton(identity: str) -> None:
    from code_api.studio.skeletons import generate

    generate(identity)


@shared_task(name="code_api.studio.tasks.group_request", soft_time_limit=90, time_limit=100)
def group_request(identity: str) -> None:
    from code_api.studio.request_grouping import generate

    generate(identity)
