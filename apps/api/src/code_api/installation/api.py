"""The Settings page's routes, operators only (settings 1, S10, S11). A change answers the whole
page, so a save needs no second read."""

from django.http import HttpRequest
from ninja import Router

from code_api import steps
from code_api.accounts.access import member, studio
from code_api.accounts.services import Role
from code_api.errors import Message
from code_api.installation import mail
from code_api.installation import services as installation
from code_api.installation._site import in_files
from code_api.installation.schemas import (
    ChoiceOut,
    GroupIn,
    GroupOut,
    OptionOut,
    SettingsOut,
    TriedOut,
)
from code_api.installation.services import Group

router = Router(tags=["studio"], auth=studio(Role.OPERATOR))


def _shown(group: Group) -> GroupOut:
    now = installation.values(group.key)
    return GroupOut(
        key=group.key,
        title=group.title,
        help=group.help,
        note=group.note(),
        locked=group.locked_by,
        tries=group.tries,
        options=[
            OptionOut(
                key=option.key,
                label=option.label,
                help=option.help,
                kind=option.kind,
                choices=[ChoiceOut(value=value, label=label) for value, label in option.choices],
                value=None if option.kind == "secret" else now[option.key],
                has_secret=option.kind == "secret" and now[option.key] is not None,
            )
            for option in group.options
        ],
    )


def _page() -> SettingsOut:
    return SettingsOut(
        groups=[_shown(group) for group in installation.groups().values()],
        files=list(in_files()),
        steps=steps.now(),
    )


@router.get("", response=SettingsOut, summary="The Settings page")
def read(request: HttpRequest) -> SettingsOut:
    return _page()


@router.post(
    "/mail/test", response={200: TriedOut, 502: Message}, summary="Mail the operator a test"
)
def try_mail(request: HttpRequest) -> TriedOut:
    to = member(request).email
    mail.test(to)
    if installation.get("mail", "mail.host") is None:
        return TriedOut(says="Written to this computer's log, since no server is set.")
    return TriedOut(says=f"Sent to {to}.")


@router.put(
    "/{key}",
    response={200: SettingsOut, 404: Message, 409: Message, 422: Message},
    summary="Change a group of settings",
)
def change(request: HttpRequest, key: str, body: GroupIn) -> SettingsOut:
    installation.keep(key, body.values, by=member(request).pk)
    return _page()
