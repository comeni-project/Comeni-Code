"""Who may use a Studio route (M4.3 spec, M4A.4).

`studio(min_role)` is the one auth class on every Studio route: nobody signed in is 401 (CA0101),
signed in below the role is 403 (CA0102). CSRF is checked on writes, as Ninja's session auth does.
Learner routes take no auth.
"""

from typing import Any

from django.http import HttpRequest
from ninja.security import SessionAuth

from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.errors import DomainError


class NotSignedIn(DomainError):
    code, status = "CA0101", 401
    says = "Sign in first."


class RoleTooLow(DomainError):
    """The step needs a higher role than the caller's."""

    code, status = "CA0102", 403
    says = "Your role cannot take this step."


def _article(role: str) -> str:
    return "an" if role[:1] in "aeiou" else "a"


class Studio(SessionAuth):
    """A session for a member who can act as `min_role`, or for anyone signed in when it is None
    (a learner's own account, M8.1); a deactivated member has no session."""

    def __init__(self, min_role: Role | None) -> None:
        super().__init__(csrf=True)
        self.min_role = min_role

    def __call__(self, request: HttpRequest) -> Any:
        # Signed out is 401 before any CSRF check, so a signed-out write reads "sign in" (#161).
        if not request.user.is_authenticated:
            raise NotSignedIn()
        return super().__call__(request)

    def authenticate(self, request: HttpRequest, key: str | None) -> Any:
        user = request.user
        assert isinstance(user, User)  # `__call__` refused anyone else
        if self.min_role is not None and not user.can_act_as(self.min_role):
            held = f"you are {_article(user.role)} {user.role}" if user.role else "you have no role"
            raise RoleTooLow(f"This needs the {self.min_role.value} role or above; {held}.")
        return user


def studio(min_role: Role) -> Studio:
    return Studio(min_role)


def signed_in() -> Studio:
    """Anyone signed in, whatever their role: a person's own account (M8.1 D4)."""
    return Studio(None)


def member(request: HttpRequest) -> User:
    """Who is asking, on a route `studio` or `signed_in` guards: it let only an account through."""
    assert isinstance(request.user, User)
    return request.user


def hold(user: User) -> None:
    """Lock the account in this transaction, for what is about to be kept for it; refused when it
    was stopped or deleted meanwhile (#652)."""
    held = User.objects.select_for_update(no_key=True).filter(pk=user.pk, is_active=True)
    if not held.exists():
        raise NotSignedIn()


def active(by: User, role: Role, to: str) -> User:
    """`by` as their account is now, not as it was when the request or the job began: still active,
    and still of `role` or above."""
    now = User.objects.filter(pk=by.pk, is_active=True).first()
    if now is None or not now.can_act_as(role):
        raise RoleTooLow(f"Only an active {role.value} or above may {to}.")
    return now
