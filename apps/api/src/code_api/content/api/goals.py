"""Goal suggestions' route (W9): anonymous; every choice is constrained to indexed candidates."""

from django.http import HttpRequest
from ninja import Router

from code_api import rates
from code_api.content import reads
from code_api.content.goals import MAX_QUERY_LENGTH, suggest
from code_api.content.schemas import GoalSuggestIn, SearchOut
from code_api.errors import DomainError, Message

router = Router(tags=["content"])


class GoalTooLong(DomainError):
    code, status = "CA0409", 422
    says = f"A goal query can be at most {MAX_QUERY_LENGTH} characters."


@router.post(
    "/suggest",
    response={200: SearchOut, 422: Message, 429: Message, 503: Message},
    summary="Suggest existing goals for a learner's words",
)
def goals_suggest(request: HttpRequest, body: GoalSuggestIn) -> SearchOut:
    rates.limit(request, "goal-suggestions")
    query = body.query.strip()
    if not query:
        raise reads.BlankSearch()
    if len(body.query) > MAX_QUERY_LENGTH:
        raise GoalTooLong()
    answer = suggest(query)
    if not answer.results:
        reads.require_built()
    return answer
