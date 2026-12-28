"""One prompt reader and one way a run is queued (AI kinds spec, A3)."""

from importlib.resources import files

import pytest
from django.db import transaction

from code_api.ai.services import NoSuchPrompt, prompt
from code_api.jobs.services import KINDS, Job, send, start

PROMPT_IDS = [
    "goal-suggestions@1",
    "draft-block@1",
    "suggest-resource@1",
    "draft-figure@1",
    "block-evaluation@1",
    "author-assistant@1",
    "connecting-text@1",
    "skeleton-drafting@1",
    "skeleton-evaluation@1",
    "request-grouping@1",
]


@pytest.mark.parametrize("identity", PROMPT_IDS)
def test_every_prompt_is_read_by_its_id(identity: str) -> None:
    name, version = identity.split("@")
    found = prompt(identity)
    assert found.id == identity
    assert found.text == files("code_api.ai.prompts").joinpath(f"{name}.v{version}.txt").read_text(
        encoding="utf-8"
    )


def test_every_prompt_file_is_an_id_in_use() -> None:
    written = {
        path.name for path in files("code_api.ai.prompts").iterdir() if path.name.endswith(".txt")
    }
    assert written == {f"{i.split('@')[0]}.v{i.split('@')[1]}.txt" for i in PROMPT_IDS}


@pytest.mark.parametrize("identity", ["no-such@1", "../secret@1", "goal-suggestions", "a/b@1"])
def test_a_prompt_there_is_not_is_refused(identity: str) -> None:
    with pytest.raises(NoSuchPrompt):
        prompt(identity)


def test_every_background_kind_says_why_it_could_not_be_queued() -> None:
    assert all(len(kind.unqueued) == 2 for kind in KINDS.values() if kind.background)


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("name", [k.name for k in KINDS.values() if k.background])
def test_a_queue_that_refuses_fails_the_job_with_its_kinds_words(name: str) -> None:
    def down() -> None:
        raise ConnectionError("no broker")

    with transaction.atomic():
        job = start(name, by=None)
        send(job, down)
    job.refresh_from_db()
    assert (job.state, job.code, job.detail) == (Job.State.FAILED, *KINDS[name].unqueued)


@pytest.mark.django_db(transaction=True)
def test_a_run_is_queued_once_its_transaction_commits() -> None:
    sent: list[str] = []
    with transaction.atomic():
        job = start("request-grouping", by=None)
        send(job, lambda: sent.append("queued"))
        assert sent == []
    assert sent == ["queued"]
