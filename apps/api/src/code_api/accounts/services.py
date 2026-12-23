"""Members, their roles and what is theirs (M4.3, M8.2 D4; part 10 spec, A3). Other apps use only
the names in `__all__`."""

from abc import ABC, abstractmethod
from enum import StrEnum
from functools import cache
from typing import ClassVar
from uuid import UUID

from django.apps import apps
from django.utils.module_loading import import_string

from code_api.accounts.access import RoleTooLow, active
from code_api.accounts.models import User
from code_api.accounts.roles import Role, can_act_as

__all__ = [
    "Judging",
    "Personal",
    "Role",
    "RoleTooLow",
    "User",
    "active",
    "active_member",
    "active_members",
    "can_act_as",
    "judging",
    "personal",
]


class Judging(StrEnum):
    """Whether someone may judge a piece of work (invariant 5): another's work; their own, which
    only an operator may judge, with a stated reason; or not at all, and why."""

    OTHER = "other"
    OWN = "own"
    TOO_LOW = "too-low"  # below a reviewer
    WROTE_IT = "wrote-it"  # their own work, and not an operator

    @property
    def allowed(self) -> bool:
        return self in (Judging.OTHER, Judging.OWN)

    @property
    def needs_reason(self) -> bool:
        return self is Judging.OWN


def judging(by: User, *, wrote: bool) -> Judging:
    """The one rule for who may approve what (invariant 5); each caller says no in its own words."""
    if not by.can_act_as(Role.REVIEWER):
        return Judging.TOO_LOW
    if not wrote:
        return Judging.OTHER
    return Judging.OWN if by.can_act_as(Role.OPERATOR) else Judging.WROTE_IT


class Personal(ABC):
    """What an app above holds of a person (part 10 spec, A3.6): what their export holds, and what
    forgetting them deletes. An app implements it and names the class in its `AppConfig`
    (`personal`), so `accounts` names no app."""

    key: ClassVar[str]  # its entry in the export

    @abstractmethod
    def export(self, user: User) -> list[dict[str, object]]: ...

    @abstractmethod
    def forget(self, user: User) -> None: ...


@cache
def personal() -> tuple[Personal, ...]:
    """Every installed app's `Personal`, in the order the apps are installed."""
    return tuple(
        import_string(path)()
        for config in apps.get_app_configs()
        for path in getattr(config, "personal", ())
    )


def active_member(public_id: UUID) -> User | None:
    """The active member with that public id, or None."""
    return User.objects.filter(public_id=public_id, is_active=True).first()


def active_members() -> list[User]:
    """Every active member, by name."""
    return list(User.objects.filter(is_active=True).order_by("name", "pk"))
