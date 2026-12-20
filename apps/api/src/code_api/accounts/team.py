"""Who is on the team, changed one at a time (M4A.2): Studio always keeps an active operator."""

from django.db import connection

from code_api.accounts.models import User
from code_api.accounts.roles import Role
from code_api.errors import DomainError

_TEAM_LOCK = 0x7EA4  # one advisory lock for every change to the team


class LastOperator(DomainError):
    code = "CA0108"
    says = "Studio needs an active operator; make someone else an operator first."


class NoSuchMember(DomainError):
    code, status = "CA0109", 404
    says = "No member has this id."


def lock() -> None:
    """Serialise team changes in this transaction. Two operators demoting each other at once would
    otherwise each lock one row and wait on the other's: a deadlock, answered 500 (#163)."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_TEAM_LOCK])


def may_stop_operating(member: User) -> None:
    """Refused when `member` is the last active operator. Read while the team lock is held, so two
    operators stepping down at once cannot both succeed."""
    if member.role != Role.OPERATOR or not member.is_active:
        return
    others = User.objects.filter(role=Role.OPERATOR, is_active=True).exclude(pk=member.pk)
    if not others.exists():
        raise LastOperator()
