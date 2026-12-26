"""Publication requires current approved prose; edits and graph changes revoke discovery."""

from typing import Any

import pytest
import reindexed
from django.test import Client
from places import SALMON
from runs import ran

from code_api.accounts.access import RoleTooLow
from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.content.index import rebuild_index
from code_api.errors import RequestError
from code_api.jobs.models import Job
from code_api.tracks import _connecting as connecting
from code_api.tracks import services as tracks
from code_api.tracks.api import out
from code_api.tracks.models import NamedTrack, RouteBundle

pytestmark = pytest.mark.django_db


@pytest.fixture
def bundle(settings: Any) -> RouteBundle:
    settings.CODE_AI_MODEL = None
    settings.CODE_AI_API_KEY = None
    rebuild_index(SALMON)
    made = connecting.request(["dna-and-genes"])
    ran(made.job_id, Job.State.REFUSED)
    made.refresh_from_db()
    return made


@pytest.fixture
def lin() -> User:
    return User.objects.create_user("lin@example.org", role=Role.REVIEWER)


def approve_all(bundle: RouteBundle, writer: Any, approver: Any) -> None:
    for item in bundle.connecting_texts.all():
        edited = tracks.review_text(
            bundle.public_id,
            item.key,
            item.version,
            "edit",
            by=writer,
            text="Connect the permitted claims to this learning goal.",
        )
        tracks.review_text(bundle.public_id, item.key, edited.version, "approve", by=approver)
    bundle.refresh_from_db()


def test_authors_cannot_approve_and_unreviewed_cannot_publish(
    bundle: RouteBundle, ada: Any, grace: Any
) -> None:
    item = bundle.connecting_texts.first()
    assert item is not None
    with pytest.raises(RoleTooLow, match="reviewer"):
        tracks.review_text(bundle.public_id, item.key, 1, "approve", by=ada)
    with pytest.raises(RequestError, match="every text"):
        tracks.publish(bundle.public_id, "DNA", by=grace)


def test_flagged_text_needs_a_note_and_stale_decision_is_refused(
    bundle: RouteBundle, grace: Any, lin: Any
) -> None:
    item = bundle.connecting_texts.earliest("pk")
    edited = tracks.review_text(
        bundle.public_id,
        item.key,
        1,
        "edit",
        by=grace,
        text="This claim needs 987654 steps to reach the goal.",
    )
    assert edited.flags
    with pytest.raises(RequestError, match="note"):
        tracks.review_text(bundle.public_id, item.key, edited.version, "approve", by=lin)
    approved = tracks.review_text(
        bundle.public_id,
        item.key,
        edited.version,
        "approve",
        by=lin,
        note="Reviewed the flagged figure.",
    )
    with pytest.raises(RequestError, match="changed"):
        tracks.review_text(
            bundle.public_id, item.key, edited.version, "approve", by=lin, note="Old tab"
        )
    assert approved.events.count() == 2


def test_publication_shares_target_set_and_edits_remove_discovery(
    bundle: RouteBundle, grace: Any, lin: Any, client: Client
) -> None:
    approve_all(bundle, grace, lin)
    first = tracks.publish(bundle.public_id, "DNA basics", by=grace)
    assert tracks.publish(bundle.public_id, "DNA", by=grace).pk == first.pk
    assert NamedTrack.objects.count() == 1
    assert len(client.get("/api/explore").json()["tracks"]) == 1
    item = bundle.connecting_texts.earliest("pk")
    tracks.review_text(
        bundle.public_id,
        item.key,
        item.version,
        "edit",
        by=grace,
        text="An updated explanation of the permitted goal claims.",
    )
    assert client.get("/api/explore").json()["tracks"] == []


def test_changed_claim_removes_track_and_forbids_old_approval(
    bundle: RouteBundle, grace: Any, lin: Any, client: Client
) -> None:
    approve_all(bundle, grace, lin)
    tracks.publish(bundle.public_id, "DNA", by=grace)
    reindexed.changed("dna-and-genes", claim="An updated DNA claim.")
    assert client.get("/api/explore").json()["tracks"] == []
    item = bundle.connecting_texts.earliest("pk")
    with pytest.raises(RequestError, match="route changed"):
        tracks.review_text(bundle.public_id, item.key, item.version, "approve", by=grace)


def test_refused_rewrite_preserves_text_and_recovers_state(bundle: RouteBundle, grace: Any) -> None:
    item = bundle.connecting_texts.earliest("pk")
    edited = tracks.review_text(
        bundle.public_id,
        item.key,
        1,
        "edit",
        by=grace,
        text="Connect the permitted claims to this goal.",
    )
    with pytest.raises(RequestError, match="unavailable"):
        tracks.rewrite(bundle.public_id, item.key, edited.version, by=grace, note="Make it clearer")
    item.refresh_from_db()
    assert item.state == "ready" and item.text == edited.text


def test_a_reviewer_cannot_approve_text_they_wrote(bundle: RouteBundle, grace: Any) -> None:
    item = bundle.connecting_texts.earliest("pk")
    edited = tracks.review_text(
        bundle.public_id,
        item.key,
        1,
        "edit",
        by=grace,
        text="Connect the permitted claims to this goal.",
    )
    with pytest.raises(RequestError, match="wrote"):
        tracks.review_text(bundle.public_id, item.key, edited.version, "approve", by=grace)
    item.refresh_from_db()
    assert item.state == "ready"


def test_an_operator_self_approves_only_with_a_reason_and_it_is_logged(
    bundle: RouteBundle, otto: Any
) -> None:
    item = bundle.connecting_texts.earliest("pk")
    edited = tracks.review_text(
        bundle.public_id,
        item.key,
        1,
        "edit",
        by=otto,
        text="Connect the permitted claims to this goal.",
    )
    with pytest.raises(RequestError, match="reason"):
        tracks.review_text(bundle.public_id, item.key, edited.version, "approve", by=otto)
    approved = tracks.review_text(
        bundle.public_id,
        item.key,
        edited.version,
        "approve",
        by=otto,
        note="Team of one; read it twice.",
    )
    assert approved.state == "approved"
    assert approved.events.latest("pk").action == "self-approve"


def test_model_text_is_approved_by_any_reviewer_and_learners_see_who_wrote_it(
    bundle: RouteBundle, grace: Any
) -> None:
    first, second = bundle.connecting_texts.order_by("pk")[:2]
    bundle.connecting_texts.filter(pk=first.pk).update(
        text="A model connects these claims for the goal."
    )
    bundle.connecting_texts.filter(pk=first.pk).update(state="ready")
    approved = tracks.review_text(bundle.public_id, first.key, first.version, "approve", by=grace)
    assert approved.state == "approved"
    tracks.review_text(
        bundle.public_id,
        second.key,
        second.version,
        "edit",
        by=grace,
        text="A person connects these claims for the goal.",
    )
    fresh = RouteBundle.objects.get(pk=bundle.pk)
    origins = {item.key: item.origin for item in out(fresh, *connecting.woven([fresh])).texts}
    assert origins[first.key] == "model" and origins[second.key] == "person"


def test_a_stuck_generation_does_not_block_writing_by_hand(bundle: RouteBundle, grace: Any) -> None:

    ran(bundle.job_id, Job.State.QUEUED, stuck=True)
    item = bundle.connecting_texts.earliest("pk")
    edited = tracks.review_text(
        bundle.public_id, item.key, 1, "edit", by=grace, text="Written by hand for this goal."
    )
    assert edited.state == "ready"


def test_a_rewrite_is_a_job_that_ends_with_its_request(bundle: RouteBundle, grace: Any) -> None:
    """Part 9 spec, J5: every model run is a job; a rewrite's is claimed and finished inside the
    reviewer's request, so none is left running, whatever the model said."""
    item = bundle.connecting_texts.earliest("pk")
    with pytest.raises(RequestError):
        tracks.rewrite(bundle.public_id, item.key, 1, by=grace, note="Shorter.")
    [job] = Job.objects.filter(kind="connecting-rewrite")
    assert job.state == Job.State.REFUSED and job.finished_at is not None
