"""Making a request (M7, D3): the one way one is made, by a learner, an author or a skeleton
(part 10 spec, A4). A live request with the same title is the same request; a fresh one is linked
to the last declined one and is grouped."""

from uuid import UUID

from django.db import IntegrityError, transaction

from code_api.accounts.services import User
from code_api.content import services as content
from code_api.errors import RequestError
from code_api.requests import _titles as titles
from code_api.requests._decisions import BadRequest
from code_api.requests._grouping import schedule
from code_api.requests.models import ContentRequest, RequestSubmission, RequestType


def open_request(
    title: str,
    description: str,
    *,
    kind: RequestType = RequestType.GOAL,
    by: User | None = None,
    region: str = "",
    proposal: dict[str, object] | None = None,
) -> tuple[ContentRequest, bool]:
    """The live request for this title, or a fresh one; and whether it was made now."""
    title, description = title.strip(), description.strip()
    if not title or len(title) > 240 or not description or len(description) > 4000:
        raise RequestError("A request needs a title (1–240) and description (1–4,000 characters).")
    key = titles.key(title)
    live = ContentRequest.objects.filter(grouping_key=key).exclude(
        state=ContentRequest.State.DECLINED
    )
    found = live.first()
    if found is not None:
        return found, False
    earlier = (
        ContentRequest.objects.filter(grouping_key=key, state=ContentRequest.State.DECLINED)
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


# A merge or a decline happened between the lookup and the lock; the learner asks again.
CHANGED = "The request queue changed while sending; try again."


def submit(
    request_id: UUID,
    title: str,
    description: str,
    *,
    missing_node_id: str | None,
    route_goals: list[str],
) -> RequestSubmission:
    """A learner's ask, once per id (D3): it joins the live request for its title, followed along
    any merge, and is that request's submission. Asked again with the same id, the same
    submission."""
    title, description = title.strip(), description.strip()
    if not title or not description:
        raise BadRequest("Write a title and description.")
    if missing_node_id and (
        missing_node_id not in route_goals or missing_node_id in content.current().nodes
    ):
        raise BadRequest("Name a missing node from the attempted route.")
    if any(len(goal) > 200 for goal in route_goals):
        raise BadRequest("Route goal IDs must fit within 200 characters.")
    with transaction.atomic():
        prior = RequestSubmission.objects.filter(idempotency_key=request_id).first()
        if prior is not None:
            if prior.title != title or prior.description != description:
                raise BadRequest("Use a new id for a new request.")
            return prior
        item, created = open_request(
            title,
            description,
            kind=ContentRequest.Type.NODE if missing_node_id else ContentRequest.Type.GOAL,
        )
        chain_ids = [item.pk]
        walker = item
        while walker.merged_request is not None:
            walker = walker.merged_request
            chain_ids.append(walker.pk)
        locked = {
            row.pk: row
            for row in ContentRequest.objects.select_for_update()
            .filter(pk__in=chain_ids)
            .order_by("pk")
        }
        item = locked[item.pk]
        while item.merged_request_id is not None:
            if item.merged_request_id not in locked:
                raise RequestError(CHANGED)
            item = locked[item.merged_request_id]
        if item.state == ContentRequest.State.DECLINED:
            # Declined between the lookup and the lock: the next try opens a fresh request.
            raise RequestError(CHANGED)
        submission, made = RequestSubmission.objects.get_or_create(
            idempotency_key=request_id,
            defaults={
                "request": item,
                "title": title,
                "description": description,
                "route_goals": sorted(set(route_goals)) if missing_node_id else [],
            },
        )
        if not made and (submission.title != title or submission.description != description):
            raise BadRequest("Use a new id for a new request.")
        return submission
