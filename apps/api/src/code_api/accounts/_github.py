"""Signing in with GitHub, set on the Settings page (settings 2, P5)."""

from allauth.socialaccount.models import SocialApp
from django.conf import settings

from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.installation import services as installation
from code_api.installation.services import Group, NotThat, Option, Values

CALLBACK = "/_allauth/accounts/github/login/callback/"


def _both(now: Values) -> None:
    if now["github.client_id"] is None and client() is not None:
        operators = User.objects.filter(is_active=True, role=Role.OPERATOR)
        if not any(each.has_usable_password() for each in operators):
            raise NotThat("No operator has a password, so nobody could sign in. Set one first.")
    if (now["github.client_id"] is None) != (now["github.client_secret"] is None):
        raise NotThat("Signing in with GitHub needs the client ID and its secret.")


GROUPS = (
    Group(
        key="github-sign-in",
        title="Sign in with GitHub",
        help="With an OAuth App of yours: Settings, Developer settings, OAuth Apps, on GitHub.",
        options=(
            Option(
                key="github.client_id",
                label="Client ID",
                help="Empty: people sign in with their email only.",
                variable="CODE_GITHUB_CLIENT_ID",
            ),
            Option(
                key="github.client_secret",
                label="Client secret",
                help="",
                variable="CODE_GITHUB_CLIENT_SECRET",
                kind="secret",
                bound_to=("github.client_id",),
            ),
        ),
        check=_both,
        note=lambda: f"Its callback URL is {settings.CODE_WEB_ORIGIN}{CALLBACK}",
    ),
)


def client() -> SocialApp | None:
    """The kept client, as allauth takes one; its table stays empty, for it keeps no secret safe."""
    if installation.group("github-sign-in").locked:
        return None  # allauth has read it from the settings
    now = installation.values("github-sign-in")
    if now["github.client_id"] is None or now["github.client_secret"] is None:
        return None
    return SocialApp(
        provider="github",
        name="GitHub",
        client_id=now["github.client_id"],
        secret=now["github.client_secret"],
    )


def offered_providers() -> set[str]:
    """The linked sign-ins that are a way in now: those with a client."""
    named = {name for name, held in settings.SOCIALACCOUNT_PROVIDERS.items() if held.get("APPS")}
    ours = client()
    return named if ours is None else named | {ours.provider}
