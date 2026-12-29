"""The connecting-text review page reads in a fixed number of queries, however many texts and
events its route has (the second audit: one per text before)."""

from typing import Any

import pytest
from django.test import Client
from places import SALMON
from runs import ran

from code_api.accounts.models import User
from code_api.content.index import rebuild_index
from code_api.jobs.models import Job
from code_api.tracks import _connecting as connecting
from code_api.tracks import services as tracks

pytestmark = pytest.mark.django_db


def test_the_review_page_reads_in_a_bounded_number_of_queries(
    settings: Any, grace: User, django_assert_max_num_queries: Any
) -> None:
    settings.CODE_AI_MODEL = None
    rebuild_index(SALMON)
    bundle = connecting.request(["salmon"])
    ran(bundle.job_id, Job.State.REFUSED)
    bundle.refresh_from_db()
    texts = list(bundle.connecting_texts.all())
    assert len(texts) > 20
    for item in texts:  # an event on every text
        tracks.review_text(bundle, item.key, "edit", expected=1, by=grace, text="Why it matters.")
    client = Client()
    client.force_login(grace)
    with django_assert_max_num_queries(15):
        assert client.get(f"/api/studio/tracks/{bundle.public_id}").status_code == 200
