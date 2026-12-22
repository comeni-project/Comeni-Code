"""Studio's part of a draft's page, until review is its own app (part 10)."""

from collections.abc import Mapping, Sequence
from typing import ClassVar

from code_api.drafts.services import Draft, DraftPart
from code_api.studio.review import sent_back
from code_api.studio.schemas import requests_out


class Requests(DraftPart):
    """The last send back, while the draft has not been submitted again (M4V.4)."""

    field: ClassVar[str] = "requests"

    def fill(self, drafts: Sequence[Draft]) -> Mapping[int, object]:
        return {draft.pk: requests_out(sent_back(draft)) for draft in drafts}
