"""One follower at a time (M4F.1): a second round while one runs skips. Real transactions."""

import threading

import pytest
from django.db import connection
from places import SALMON

from code_api.content.models import IndexBuild
from code_api.landing import services as follow
from code_api.landing.services import FolderSource


@pytest.mark.django_db(transaction=True)
def test_a_second_follow_while_one_runs_skips() -> None:
    held, release = threading.Event(), threading.Event()

    def hold() -> None:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(%s)", [follow.FOLLOW_LOCK])
            held.set()
            release.wait(10)
            cursor.execute("SELECT pg_advisory_unlock(%s)", [follow.FOLLOW_LOCK])
        connection.close()

    holder = threading.Thread(target=hold)
    holder.start()
    held.wait(10)
    try:
        done = follow.follow(FolderSource(SALMON))
    finally:
        release.set()
        holder.join()
    assert done.skipped and IndexBuild.objects.count() == 0
    assert follow.follow(FolderSource(SALMON)).build is not None  # free again


@pytest.mark.django_db(transaction=True)
def test_a_follow_that_waits_takes_its_turn() -> None:
    """A landing needs the index at main's head, so it waits for the round that is running."""
    held, release = threading.Event(), threading.Event()

    def hold() -> None:
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_lock(%s)", [follow.FOLLOW_LOCK])
            held.set()
            release.wait(10)
            cursor.execute("SELECT pg_advisory_unlock(%s)", [follow.FOLLOW_LOCK])
        connection.close()

    holder = threading.Thread(target=hold)
    holder.start()
    held.wait(10)
    threading.Timer(0.3, release.set).start()
    done = follow.follow(FolderSource(SALMON), wait=True)
    holder.join()
    assert not done.skipped and done.build is not None
