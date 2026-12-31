"""The Settings page's routes, operators only (settings 1, S10, S11). A change answers the whole
page, so a save needs no second read."""

from django.http import HttpRequest
from ninja import Router

from code_api.accounts.access import member, studio
from code_api.accounts.services import Role
from code_api.errors import Message
from code_api.installation import services as installation
from code_api.installation._site import in_files
from code_api.installation.schemas import OptionIn, OptionOut, SettingsOut

router = Router(tags=["studio"], auth=studio(Role.OPERATOR))


def _page() -> SettingsOut:
    return SettingsOut(
        options=[
            OptionOut(
                key=option.key,
                label=option.label,
                help=option.help,
                value=installation.get(option.key),
                locked=None if option.pinned is None else option.variable,
            )
            for option in installation.options().values()
        ],
        files=list(in_files()),
    )


@router.get("", response=SettingsOut, summary="The Settings page")
def read(request: HttpRequest) -> SettingsOut:
    return _page()


@router.put(
    "/{key}",
    response={200: SettingsOut, 404: Message, 409: Message, 422: Message},
    summary="Change a setting",
)
def change(request: HttpRequest, key: str, body: OptionIn) -> SettingsOut:
    installation.keep(key, body.value, by=member(request).pk)
    return _page()
