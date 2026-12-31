"""allauth's hooks (M8.1): where sign-up is open, anyone 13 or older signs up, with a verified
address; elsewhere an operator adds people (`people.add`).

An email account verifies its address with a mailed six-digit code
(D1); a GitHub account takes the address GitHub verified, after the page recorded the 13-or-older
confirmation in the session (D2).
"""

import dataclasses
import secrets
from datetime import datetime
from typing import Any
from urllib.parse import urlencode

from allauth.account.adapter import DefaultAccountAdapter
from allauth.account.models import EmailAddress
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.headless.adapter import DefaultHeadlessAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.models import SocialApp, SocialLogin
from allauth.socialaccount.providers.base import AuthProcess
from django.db import transaction
from django.http import HttpRequest, HttpResponseRedirect, JsonResponse

from code_api.accounts._github import client
from code_api.accounts.account import unproven
from code_api.accounts.models import User
from code_api.site import sign_up_open

# Where `POST /api/account/age` records the confirmation until GitHub's sign-up reads it.
AGE_KEY = "code_age_confirmed"


class AccountAdapter(DefaultAccountAdapter):  # type: ignore[misc]
    def generate_email_verification_code(self) -> str:
        """Six digits, as the SignUp board shows (D1); allauth caps the attempts."""
        return f"{secrets.randbelow(10**6):06d}"

    def is_open_for_signup(self, request: HttpRequest) -> bool:
        return sign_up_open()

    def set_password(self, user: User, password: str) -> None:
        """Write the password and nothing else, and only over the one the caller read, on an
        account still active. allauth saves the whole row it read earlier, which undid a
        deactivation made meanwhile, and let one link be used twice at once (#648)."""
        read = user.password
        user.set_password(password)
        same = User.objects.filter(
            pk=user.pk, is_active=True, password=read, link_count=user.link_count
        )
        if not same.update(password=user.password):
            raise self._refused("invalid_password_reset")

    @transaction.atomic
    def confirm_email(self, request: HttpRequest, email_address: EmailAddress) -> bool:
        """The mailed code proves an address for an account still there. A browser may hold its
        code step after an operator removed the account, and allauth would write the address back
        onto what is left of it."""
        there = User.objects.select_for_update().filter(pk=email_address.user_id, is_active=True)
        if not there.exists():
            raise self._refused("incorrect_code")
        return bool(super().confirm_email(request, email_address))

    def _refused(self, code: str) -> ImmediateHttpResponse:
        """allauth's own refusal of a key, where it leaves its hook no way to refuse."""
        said = self.validation_error(code)
        errors = [{"message": said.message, "code": said.code, "param": "key"}]
        return ImmediateHttpResponse(JsonResponse({"status": 400, "errors": errors}, status=400))


def _verified_address(sociallogin: SocialLogin) -> str | None:
    """GitHub's primary verified address, else any verified one; None when GitHub vouches for
    none."""
    verified = [address for address in sociallogin.email_addresses if address.verified]
    primary = [address for address in verified if address.primary]
    chosen = (primary or verified)[:1]
    return chosen[0].email if chosen else None


def _held_by_a_verified_account(address: str) -> bool:
    return bool(EmailAddress.objects.filter(email__iexact=address, verified=True).exists())


class SocialAccountAdapter(DefaultSocialAccountAdapter):  # type: ignore[misc]
    """GitHub sign-up (D1, D2). A GitHub account already linked signs in: sign-in is not sign-up,
    so it needs no confirmation. GitHub never signs a person into an account by its email
    (`SOCIALACCOUNT_EMAIL_AUTHENTICATION` is off)."""

    def list_apps(
        self, request: HttpRequest, provider: str | None = None, client_id: str | None = None
    ) -> list[SocialApp]:
        """Those of `.env`, and the one an operator set on the Settings page."""
        found: list[SocialApp] = super().list_apps(request, provider, client_id)
        ours = client()
        if ours is not None:
            asked = provider in (None, ours.provider) and client_id in (None, ours.client_id)
            found += [ours] if asked else []
        return found

    def is_open_for_signup(self, request: HttpRequest, sociallogin: SocialLogin) -> bool:
        """A new GitHub account: the visitor confirmed 13 or older, GitHub vouches for an
        address, and no verified account holds it. Otherwise allauth answers signup_closed."""
        address = _verified_address(sociallogin)
        return (
            sign_up_open()
            and request.session.get(AGE_KEY) is not None
            and address is not None
            and not _held_by_a_verified_account(address)
        )

    def pre_social_login(self, request: HttpRequest, sociallogin: SocialLogin) -> None:
        """Before a new GitHub account is made, an account that only claimed GitHub's verified
        address, and never proved it, gives way (D1). Linking to the account signed in is refused
        until it is designed: a link outlives every new password (#650)."""
        if sociallogin.state.get("process") == AuthProcess.CONNECT:
            back = sociallogin.get_redirect_url(request) or "/"
            query = urlencode({"error": "denied", "error_process": "connect"})
            raise ImmediateHttpResponse(HttpResponseRedirect(f"{back}?{query}"))
        address = _verified_address(sociallogin)
        new = address is not None and not sociallogin.is_existing
        if new and self.is_open_for_signup(request, sociallogin):
            unproven().filter(email__iexact=address).delete()

    def populate_user(self, request: HttpRequest, sociallogin: SocialLogin, data: Any) -> User:
        user: User = super().populate_user(request, sociallogin, data)
        # The account keeps only the one address GitHub verified: an unverified address GitHub
        # lists must never reach it, where a later reset would mark it verified (final review).
        address = _verified_address(sociallogin)
        if address is not None:
            user.email = address
            sociallogin.email_addresses = [EmailAddress(email=address, verified=True, primary=True)]
        extra = sociallogin.account.extra_data
        user.name = str(extra.get("name") or extra.get("login") or "")
        # GitHub sends the whole public profile, at every sign-in: only what is used is kept.
        sociallogin.account.extra_data = {
            key: extra[key] for key in ("name", "login") if key in extra
        }
        return user

    def save_user(self, request: HttpRequest, sociallogin: SocialLogin, form: Any = None) -> User:
        stamp = request.session.pop(AGE_KEY, None)
        saved: User = super().save_user(request, sociallogin, form)
        saved.age_confirmed_at = datetime.fromisoformat(stamp) if stamp else None
        saved.save(update_fields=["age_confirmed_at"])
        return saved


class HeadlessAdapter(DefaultHeadlessAdapter):  # type: ignore[misc]
    """allauth's payloads name a user by `public_id`, never the database key (M4A.1, #162)."""

    def user_as_dataclass(self, user: User) -> Any:
        payload = super().user_as_dataclass(user)
        return dataclasses.replace(payload, id=str(user.public_id) if user.pk else None)
