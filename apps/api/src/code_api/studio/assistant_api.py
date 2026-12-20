"""Author-only S15 chat routes; each proposed edit remains an ordinary draft proposal."""

from uuid import UUID

from django.http import HttpRequest
from ninja import Router

from code_api.accounts.access import member, studio
from code_api.accounts.roles import Role
from code_api.errors import Message
from code_api.studio import assistant_chat
from code_api.studio.ai_schemas import (
    AssistantSessionCreateIn,
    AssistantSessionListOut,
    AssistantSessionOut,
    AssistantTurnIn,
)

router = Router(tags=["studio"], auth=studio(Role.AUTHOR))
ERRORS = {403: Message, 404: Message, 409: Message, 422: Message}


@router.get("/sessions", response=list[AssistantSessionListOut])
def sessions(request: HttpRequest) -> list[AssistantSessionListOut]:
    return assistant_chat.list_sessions(by=member(request))


@router.post("/sessions", response={200: AssistantSessionOut, **ERRORS})
def create_session(request: HttpRequest, body: AssistantSessionCreateIn) -> AssistantSessionOut:
    return assistant_chat.create_session(body.draft_id, by=member(request))


@router.get("/sessions/{identity}", response={200: AssistantSessionOut, 404: Message})
def read_session(request: HttpRequest, identity: UUID) -> AssistantSessionOut:
    return assistant_chat.get_session(identity, by=member(request))


@router.post("/sessions/{identity}/turns", response={200: AssistantSessionOut, **ERRORS})
def send_turn(request: HttpRequest, identity: UUID, body: AssistantTurnIn) -> AssistantSessionOut:
    return assistant_chat.send_turn(identity, body.request_id, body.text, by=member(request))
