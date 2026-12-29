"""Studio's AI routes (M5.1 spec, M5G.7), operators only: each asks `_settings` or `_usage` and
answers the page's whole state, so a save needs no second read (AI kinds spec, A4)."""

from django.http import HttpRequest
from ninja import Router

from code_api.accounts.access import member, studio
from code_api.accounts.services import Role
from code_api.ai import _settings, _usage, chatgpt
from code_api.ai._settings import NotUsable
from code_api.ai.resolve import Refused
from code_api.ai.schemas import (
    AISettingsOut,
    ConnectionChangeIn,
    ConnectionIn,
    SignInOut,
    SignInStateOut,
    SiteIn,
    UsageOut,
)
from code_api.errors import Message

router = Router(tags=["studio"], auth=studio(Role.OPERATOR))


@router.get("/settings", response=AISettingsOut, summary="The AI page's state")
def read_settings(request: HttpRequest) -> AISettingsOut:
    return _settings.state()


@router.post(
    "/connections", response={200: AISettingsOut, 422: Message}, summary="Add a connection"
)
def add_connection(request: HttpRequest, body: ConnectionIn) -> AISettingsOut:
    return _settings.add(body)


@router.put(
    "/connections/{connection_id}",
    response={200: AISettingsOut, 404: Message, 422: Message},
    summary="Change a connection",
)
def change_connection(
    request: HttpRequest, connection_id: int, body: ConnectionChangeIn
) -> AISettingsOut:
    return _settings.change(connection_id, body)


@router.delete(
    "/connections/{connection_id}",
    response={200: AISettingsOut, 404: Message},
    summary="Remove a connection",
)
def remove_connection(request: HttpRequest, connection_id: int) -> AISettingsOut:
    return _settings.remove(connection_id)


@router.post(
    "/connections/{connection_id}/test",
    response={200: AISettingsOut, 404: Message},
    summary="Test a connection",
)
def test_connection(request: HttpRequest, connection_id: int) -> AISettingsOut:
    """One short call through the connection's first model, recorded (M5G.3)."""
    return _settings.test(connection_id, by=member(request))


@router.put(
    "/sites/{key}",
    response={200: AISettingsOut, 404: Message, 409: Message, 422: Message},
    summary="Set a call site's model, cap and call settings",
)
def set_site(request: HttpRequest, key: str, body: SiteIn) -> AISettingsOut:
    return _settings.set_site(key, body)


@router.post(
    "/chatgpt/sign-in", response={200: SignInOut, 422: Message}, summary="Start a ChatGPT sign-in"
)
def start_sign_in(request: HttpRequest) -> SignInOut:
    started = chatgpt.start()
    if isinstance(started, Refused):
        raise NotUsable(started)
    return SignInOut(user_code=started.user_code, link=started.link, expires_at=started.expires_at)


@router.get(
    "/chatgpt/sign-in",
    response={200: SignInStateOut, 422: Message},
    summary="Ask once whether the code was approved",
)
def poll_sign_in(request: HttpRequest) -> SignInStateOut:
    polled = chatgpt.poll()
    if isinstance(polled, Refused):
        raise NotUsable(polled)
    return SignInStateOut(state=polled)


@router.get("/usage", response=UsageOut, summary="What the call sites used")
def usage(request: HttpRequest, range: str = "month") -> UsageOut:  # noqa: A002
    return _usage.usage(range)
