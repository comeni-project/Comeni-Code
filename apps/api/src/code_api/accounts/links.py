"""The one link that sets a password (self-hosting part 5, A2): allauth's own, signed with one more
number, so a change to the account, or to the operator who made the link, ends it."""

from allauth.account.adapter import get_adapter
from allauth.account.utils import user_pk_to_url_str
from django.contrib.auth.tokens import PasswordResetTokenGenerator

from code_api.accounts.models import User


class LinkTokens(PasswordResetTokenGenerator):
    """`ACCOUNT_PASSWORD_RESET_TOKEN_GENERATOR`: mailed links and an operator's alike. Django
    signs the password, the last sign-in and the address; `link_count` is what `people` raises."""

    def _make_hash_value(self, user: User, timestamp: int) -> str:
        return f"{super()._make_hash_value(user, timestamp)}|{user.link_count}"


def link_for(user: User) -> str:
    """A link for the account as it is now, at the page that reads it after the `#`."""
    key = f"{user_pk_to_url_str(user)}-{LinkTokens().make_token(user)}"
    link: str = get_adapter().get_reset_password_from_key_url(key)
    return link
