"""The human gate precedes normal draft creation; stages follow the existing workflow."""

from typing import Any

import pytest
import work
from places import SALMON

from code_api.content.index import rebuild_index
from code_api.drafts.services import Draft
from code_api.requests import _implementing as implementing
from code_api.requests import services as requests
from code_api.requests.api import StartWorkIn
from code_schema import Level
from code_schema.node import MAX_MINUTES


def _made(title: str, description: str, **kwargs: Any) -> Any:
    """A request made as any maker makes one."""
    from code_api.requests.services import open_request

    return open_request(title, description, **kwargs)[0]


pytestmark = pytest.mark.django_db


def test_start_requires_accept_and_is_idempotent(ada: Any) -> None:
    rebuild_index(SALMON)
    item = _made("DNA pairing", "Explain complementary bases.")
    args: dict[str, Any] = {
        "by": ada,
        "node_id": "dna-pairing",
        "claim": "Pair complementary bases.",
        "region": "foundations",
        "level": Level.INTRODUCTORY,
        "minutes": 5,
    }
    # Pick a real registered region rather than relying on fixture naming.
    from code_api.content.models import Region

    args["region"] = Region.objects.earliest("position").id
    with pytest.raises(requests.RequestError, match="Accept"):
        work.start(item.public_id, 1, **args)
    requests.decide(item.public_id, "accept", expected_version=1, by=ada)
    made = work.start(item.public_id, 2, **args)
    retry = work.start(item.public_id, 2, **args)
    assert made.draft_id == retry.draft_id and Draft.objects.count() == 1
    assert implementing.stage(made) == "writing"
    assert made.draft is not None
    made.draft.state = "submitted"
    assert implementing.stage(made) == "waiting for review"


def test_assignment_rejects_stale_version_and_non_author(ada: Any, grace: Any) -> None:
    item = _made("DNA pairing", "Explain complementary bases.")
    requests.decide(item.public_id, "accept", expected_version=1, by=ada)
    work.assign(item.public_id, 2, grace.public_id, by=ada)
    with pytest.raises(requests.RequestError, match="changed"):
        work.assign(item.public_id, 2, None, by=ada)
    grace.role = ""
    grace.save(update_fields=["role"])
    with pytest.raises(requests.RequestError, match="active author"):
        work.assign(item.public_id, 3, grace.public_id, by=ada)


def test_a_request_may_start_a_node_as_long_as_any_other() -> None:
    # #562: 480 here, 600 in node.yaml.
    given: dict[str, Any] = {"version": 1, "node_id": "a", "claim": "A.", "region": "statistics"}
    assert StartWorkIn(**given, minutes=MAX_MINUTES).minutes == MAX_MINUTES
    with pytest.raises(ValueError, match="less than or equal to 600"):
        StartWorkIn(**given, minutes=MAX_MINUTES + 1)
