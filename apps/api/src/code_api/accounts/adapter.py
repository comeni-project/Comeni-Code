"""allauth's hooks (M8.1): anyone 13 or older signs up, with a verified address.

Sign-up never looks at invites; an invite grants its role to a signed-in account afterwards
(`invites.accept`, D3). An email account verifies its address with a mailed six-digit code
(D1); a GitHub account takes the address GitHub verified, after the page recorded the 13-or-older
confirmation in the session (D2).
"""

import dataclasses
import secrets
from datetime import datetime
from typing import Any

from allauth.account.adapter import DefaultAccountAdapter
from allauth.account.models import EmailAddress
from allauth.headless.adapter import DefaultHeadlessAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.models import SocialLogin
from django.http import HttpRequest

from code_api.accounts.models import User

# Where `POST /api/account/age` records the confirmation until GitHub's sign-up reads it.
AGE_KEY = "code_age_confirmed"


class AccountAdapter(DefaultAccountAdapter):  # type: ignore[misc]
    def generate_email_verification_code(self) -> str:
        """Six digits, as the SignUp board shows (D1); allauth caps the attempts."""
        return f"{secrets.randbelow(10**6):06d}"

    def is_open_for_signup(self, request: HttpRequest) -> bool:
        return True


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

    def is_open_for_signup(self, request: HttpRequest, sociallogin: SocialLogin) -> bool:
        """A new GitHub account: the visitor confirmed 13 or older, GitHub vouches for an
        address, and no verified account holds it. Otherwise allauth answers signup_closed."""
        address = _verified_address(sociallogin)
        return (
            request.session.get(AGE_KEY) is not None
            and address is not None
            and not _held_by_a_verified_account(address)
        )

    def pre_social_login(self, request: HttpRequest, sociallogin: SocialLogin) -> None:
        """Before a new GitHub account is made, an account that only claimed GitHub's verified
        address, and never proved it, gives way (D1)."""
        address = _verified_address(sociallogin)
        if sociallogin.is_existing or address is None or request.session.get(AGE_KEY) is None:
            return
        if _held_by_a_verified_account(address):
            return
        User.objects.filter(email__iexact=address, role="", socialaccount__isnull=True).delete()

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
