"""Who is asking, and of what site; and the age a GitHub sign-up needs (M4A.3, M8.1 D2)."""

from django.http import HttpRequest
from django.middleware.csrf import get_token
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.utils import check_csrf

from code_api import site
from code_api.accounts.adapter import AGE_KEY
from code_api.accounts.models import User
from code_api.accounts.schemas import MemberOut
from code_api.errors import DomainError, Message
from code_api.installation import services as installation
from code_api.learning import services as evidence

router = Router(tags=["accounts"])


class AgeNeedsCsrf(DomainError):
    code, status = "CA0114", 403
    says = "Confirming your age needs the page's CSRF token."


class SiteFactsOut(Schema):
    """What a page must know about its site (self-hosting part 5, A5)."""

    authoring: bool  # whether lessons are written here; false where they are published ones
    sign_up: bool  # whether anyone may make an account, or an operator adds people
    mail: bool  # whether it sends mail: a forgotten password, a code
    run_by: str | None  # who runs it, in their words, for the privacy page (part 7, I9)

    @staticmethod
    def now() -> SiteFactsOut:
        return SiteFactsOut(
            authoring=site.authoring(),
            sign_up=site.sign_up_open(),
            mail=site.sends_mail(),
            run_by=installation.get("site", "site.run_by"),
        )


class MeOut(Schema):
    user: MemberOut | None
    # What the account's log holds (self-hosting part 2, A1); a browser with the same asks nothing.
    evidence: str | None = None
    site: SiteFactsOut


@router.get("/me", response=MeOut)
def me(request: HttpRequest) -> MeOut:
    """Who is signed in, or null. Always 200: signed out is not an error (M4A.3).

    It also hands out the CSRF cookie: every page asks this first, so the first write in a fresh
    browser (a password reset opened from an email) carries a token (#234).
    """
    get_token(request)
    user = request.user
    if not isinstance(user, User):
        return MeOut(user=None, site=SiteFactsOut.now())
    return MeOut(
        user=MemberOut.of(user), evidence=evidence.fingerprint(user), site=SiteFactsOut.now()
    )


@router.post("/account/age", response={204: None, 403: Message})
def confirm_age(request: HttpRequest) -> Status[None]:
    """Record in the session that the visitor confirmed 13 or older, before GitHub's redirect;
    a new GitHub account needs it (M8.1 D2). It changes the session, so it needs the CSRF token."""
    if check_csrf(request) is not None:
        raise AgeNeedsCsrf()
    request.session[AGE_KEY] = timezone.now().isoformat()
    return Status(204, None)
