"""The jobs' beat tasks (part 9 spec, J4): stuck written each minute, old attempts pruned daily."""

from celery import shared_task

from code_api.jobs import lifecycle


@shared_task(name="code_api.jobs.tasks.mark_stuck")
def mark_stuck() -> None:
    lifecycle.mark_stuck()


@shared_task(name="code_api.jobs.tasks.prune")
def prune() -> None:
    lifecycle.prune()
