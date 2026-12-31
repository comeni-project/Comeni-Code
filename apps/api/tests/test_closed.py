"""A restored site that nobody has opened answers nothing and sends nothing (part 8, B8)."""

from typing import Any

import pytest
from celery import shared_task
from django.test import Client

from code_api.health.heartbeat import heartbeat, last_heartbeat

ran: list[int] = []


@shared_task(name="tests.closed.sends")
def sends(what: int) -> int:
    ran.append(what)
    return what


@pytest.mark.django_db
@pytest.mark.parametrize(
    "path", ["/api/me", "/api/explore", "/_allauth/browser/v1/config", "/api/docs", "/api/health/x"]
)
def test_it_answers_nobody(client: Client, settings: Any, path: str) -> None:
    settings.CODE_CLOSED = True
    answer = client.get(path)
    assert (answer.status_code, answer.json()["code"]) == (503, "CA0122")


@pytest.mark.django_db
def test_its_health_can_be_asked(client: Client, settings: Any) -> None:
    settings.CODE_CLOSED = True
    assert "checks" in client.get("/api/health").json()


def test_no_task_runs_but_the_one_that_says_the_worker_is_alive(settings: Any) -> None:
    ran.clear()
    assert sends(1) == 1
    settings.CODE_CLOSED = True
    assert sends(2) is None and sends.apply(args=(3,)).get() is None and ran == [1]
    before = last_heartbeat()
    heartbeat.apply()
    assert last_heartbeat() != before
