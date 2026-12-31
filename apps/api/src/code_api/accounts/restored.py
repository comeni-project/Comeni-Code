"""The people of a restored site, seen from the server before it opens (self-hosting part 8, B9):
who can enter, and what an older list has undone."""

from dataclasses import dataclass

from django.db import DatabaseError

from code_api.accounts.account import anonymise
from code_api.accounts.models import User


@dataclass(frozen=True)
class Since:
    """What was done to these accounts after the copy was made."""

    deleted: list[User]
    changed: list[str]


def since(before: str) -> Since | None:
    """By the database that was live until the restore, under that connection. None where it is not
    here, or held nobody: a new server."""
    fields = ("public_id", "role", "is_active", "deleted_at")
    try:
        found = list(User.objects.using(before).values_list(*fields))
    except DatabaseError:
        return None
    then = {public_id: rest for public_id, *rest in found}
    deleted, changed = [], []
    for person in User.objects.filter(deleted_at__isnull=True).order_by("email"):
        if person.public_id not in then:
            continue
        role, active, gone = then[person.public_id]
        if gone:
            deleted.append(person)
        elif person.is_active and not active:
            changed.append(f"{person.email} was deactivated")
        elif person.role != role:
            changed.append(f"{person.email} was made {role or 'a learner'}")
    return Since(deleted, changed) if found else None


def delete_again(people: list[User]) -> None:
    for person in people:
        anonymise(person)


def team() -> list[User]:
    return list(User.objects.filter(is_active=True).exclude(role="").order_by("role", "email"))


def learners() -> int:
    return User.objects.filter(is_active=True, role="").count()


def named(email: str) -> User | None:
    return User.objects.filter(email__iexact=email, is_active=True).first()
