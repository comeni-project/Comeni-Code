"""Studio's parts of a draft's page, until review and landing are their own apps (part 10)."""

from collections.abc import Mapping, Sequence
from typing import ClassVar

from code_api.drafts.services import Draft, DraftPart
from code_api.studio.models import LandingDraft
from code_api.studio.review import sent_back
from code_api.studio.schemas import requests_out


class Landing(DraftPart):
    """The live landing each draft is in, if any (M4.6 spec, M4L.5): one query for all."""

    field: ClassVar[str] = "landing"

    def fill(self, drafts: Sequence[Draft]) -> Mapping[int, object]:
        held = LandingDraft.objects.filter(draft__in=drafts, live=True).select_related("landing")
        return {entry.draft_id: entry.landing.public_id for entry in held}


class Requests(DraftPart):
    """The last send back, while the draft has not been submitted again (M4V.4)."""

    field: ClassVar[str] = "requests"

    def fill(self, drafts: Sequence[Draft]) -> Mapping[int, object]:
        return {draft.pk: requests_out(sent_back(draft)) for draft in drafts}
