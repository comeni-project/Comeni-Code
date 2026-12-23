"""Making a request (M7, D3): the one way one is made, by a learner, an author or a skeleton
(part 10 spec, A4). A live request with the same title is the same request; a fresh one is linked
to the last declined one and is grouped."""

from django.db import IntegrityError, transaction

from code_api.accounts.services import User
from code_api.errors import RequestError
from code_api.requests import _titles as titles
from code_api.requests._grouping import schedule
from code_api.requests.models import ContentRequest


def open_request(
    title: str,
    description: str,
    *,
    kind: str = "goal",
    by: User | None = None,
    region: str = "",
    proposal: dict[str, object] | None = None,
) -> tuple[ContentRequest, bool]:
    """The live request for this title, or a fresh one; and whether it was made now."""
    title, description = title.strip(), description.strip()
    if not title or len(title) > 240 or not description or len(description) > 4000:
        raise RequestError("A request needs a title (1–240) and description (1–4,000 characters).")
    key = titles.key(title)
    live = ContentRequest.objects.filter(grouping_key=key).exclude(state="declined")
    found = live.first()
    if found is not None:
        return found, False
    earlier = (
        ContentRequest.objects.filter(grouping_key=key, state="declined")
        .order_by("-updated_at", "-pk")
        .first()
    )
    try:
        with transaction.atomic():
            made = ContentRequest.objects.create(
                grouping_key=key,
                title=title,
                description=description,
                request_type=kind,
                earlier=earlier,
                created_by=by,
                region=region,
                proposal=proposal or {},
            )
            schedule(made)
        return made, True
    except IntegrityError:
        # Another ask opened it first; theirs is the live one.
        return live.get(), False
