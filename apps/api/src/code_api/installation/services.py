"""A site's settings: each declared once, in a group, by the app that uses it, and read when it is
used (settings 1, S1 to S3; settings 2, P1 and P2). The API, the worker and beat are separate
programs, so a value is never copied into Django's settings, and a change needs no restart.

An app names its groups in its `AppConfig` (`settings_groups`). `.env` wins over the page, for a
whole group: values of one mail server from two places would be a server nobody described."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import cache
from typing import Literal

from django.apps import apps
from django.conf import settings
from django.db import connection, transaction
from django.utils.module_loading import import_string

from code_api import secrets
from code_api.config.env import on_this_computer
from code_api.errors import DomainError
from code_api.installation.models import Kept

__all__ = [
    "Group",
    "Kept",
    "NoSuchOption",
    "NotThat",
    "Option",
    "SetInFiles",
    "Values",
    "get",
    "group",
    "groups",
    "keep",
    "lost",
    "mail_reaches_people",
    "only_here",
    "values",
]

Values = Mapping[str, str | None]


class NoSuchOption(DomainError):
    code, status = "CA0123", 404
    says = "No setting has that name."


class SetInFiles(DomainError):
    code = "CA0124"

    def __init__(self, found: Group) -> None:
        super().__init__(f"{found.title} is set by {found.locked_by} in .env, which wins.")


class NotThat(DomainError):
    """A value a setting cannot hold, in a sentence."""

    code, status = "CA0125", 422


def _any(value: str) -> str:
    return value


@dataclass(frozen=True)
class Option:
    key: str
    label: str
    help: str  # one line: what it is, and where it shows
    variable: str  # what sets it in `.env`; Django's settings hold it by the same name
    kind: Literal["text", "pick", "secret"] = "text"
    choices: tuple[tuple[str, str], ...] = ()  # each value and its label
    default: str | None | Callable[[], str] = None
    # What `.env` says, and by which variable, where that is not this one's own value.
    pins: Callable[[], tuple[str, str] | None] | None = None
    check: Callable[[str], str] = _any  # the value as it is kept, or `NotThat`
    # A secret is entered again when one of these changes: it is theirs, and must reach no other.
    bound_to: tuple[str, ...] = ()
    goes_with: str | None = None  # without that one, a secret is forgotten: it opens nothing

    @property
    def pinned_by(self) -> tuple[str, str] | None:
        """The variable in `.env` that sets it, and to what."""
        if self.pins is not None:
            return self.pins()
        value = getattr(settings, self.variable)
        return None if value is None else (self.variable, str(value))

    @property
    def pinned(self) -> str | None:
        by = self.pinned_by
        return None if by is None else by[1]

    @property
    def fallback(self) -> str | None:
        return self.default() if callable(self.default) else self.default

    def read(self, given: str) -> str:
        if self.kind == "pick" and given not in dict(self.choices):
            raise NotThat(f"{self.label} is one of: {', '.join(dict(self.choices).values())}.")
        return self.check(given)


def _together(now: Values) -> None:
    return None


@dataclass(frozen=True)
class Group:
    key: str
    title: str
    options: tuple[Option, ...]  # the first switches the group: without it there is none
    help: str = ""
    check: Callable[[Values], None] = _together  # what the values must be together, or `NotThat`
    note: Callable[[], str | None] = field(default=lambda: None)  # what the page says besides
    after: Callable[[], object] | None = None  # what a change sets going, once it is saved
    first: bool = False  # before the others on the page
    tries: str | None = None  # the label of its test, which `installation/api.py` runs

    @property
    def switch(self) -> Option:
        return self.options[0]

    @property
    def locked_by(self) -> str | None:
        by = self.switch.pinned_by
        return None if by is None else by[0]

    @property
    def locked(self) -> bool:
        return self.locked_by is not None


@cache
def groups() -> dict[str, Group]:
    declared: list[Group] = [
        found
        for config in apps.get_app_configs()
        for path in getattr(config, "settings_groups", ())
        for found in import_string(path)
    ]
    keys = [option.key for found in declared for option in found.options]
    assert len(set(keys)) == len(keys), "two settings have one key"
    return {found.key: found for found in sorted(declared, key=lambda found: not found.first)}


def group(key: str) -> Group:
    found = groups().get(key)
    if found is None:
        raise NoSuchOption()
    return found


def _kept(found: Group) -> dict[str, str]:
    keys = [option.key for option in found.options]
    return dict(Kept.objects.filter(key__in=keys).values_list("key", "value"))


def _opened(option: Option, value: str | None) -> str | None:
    if option.kind != "secret" or value is None:
        return value
    return secrets.open_(value.encode())  # None when it cannot be read any more


def values(key: str) -> dict[str, str | None]:
    """A group's values now: `.env`'s, else what the page kept, else each default."""
    found = group(key)
    if found.locked:
        return {
            option.key: option.pinned if option.pinned is not None else option.fallback
            for option in found.options
        }
    kept = _kept(found)
    if found.switch.key not in kept:
        return {option.key: option.fallback for option in found.options}
    return {
        option.key: _opened(option, kept[option.key]) if option.key in kept else option.fallback
        for option in found.options
    }


def get(key: str, option: str) -> str | None:
    return values(key)[option]


def lost() -> list[Option]:
    """Kept secrets that cannot be read any more, since the key that seals them changed."""
    found = [group for group in groups().values() if not group.locked]
    kept = dict(Kept.objects.values_list("key", "value"))
    return [
        option
        for group in found
        for option in group.options
        if option.kind == "secret"
        and option.key in kept
        and _opened(option, kept[option.key]) is None
    ]


def only_here() -> bool:
    """Whether only this computer reaches the site, whose log is then where its mail is read."""
    return on_this_computer(settings.CODE_WEB_ORIGIN)


def mail_reaches_people() -> bool:
    return only_here() or get("mail", "mail.host") is not None


@transaction.atomic
def keep(key: str, given: Values, *, by: int) -> None:
    """Keep a group whole. A secret that is not given stays; any other is then empty. `by` is an
    account's key."""
    found = group(key)
    if found.locked:
        raise SetInFiles(found)
    if set(given) - {option.key for option in found.options}:
        raise NoSuchOption()
    with connection.cursor() as cursor:
        # One at a time: a password that is left alone belongs to the server read here.
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [f"settings:{key}"])
    hidden = {option.key for option in found.options if option.kind == "secret"}
    typed = {
        name: value if name in hidden else value.strip()
        for name, value in given.items()
        if value and value.strip()
    }
    before = _kept(found)
    after: dict[str, str] = {}
    defaults = {option.key: option.fallback for option in found.options}
    if found.switch.key in typed:
        for option in found.options:
            if option.key in typed:
                after[option.key] = option.read(typed[option.key])
    now, was = defaults | after, defaults | before
    left_alone: set[str] = set()
    for option in found.options:
        if option.goes_with is not None and now[option.goes_with] is None:
            after.pop(option.key, None)
            now[option.key] = None
        elif after and option.key in hidden & before.keys() - after.keys():
            left_alone.add(option.key)
            if any(was[name] != now[name] for name in option.bound_to):
                raise NotThat(f"Enter the {option.label.lower()} again: it was for another one.")
            now[option.key] = _opened(option, before[option.key])
    found.check(now)
    for option in found.options:
        # A default is not kept, so that a better one of a later release reaches the site.
        if option.key in after and (option is found.switch or now[option.key] != option.fallback):
            value = after[option.key]
            if option.kind == "secret":
                value = secrets.seal(value).decode()
            Kept.objects.update_or_create(
                key=option.key, defaults={"value": value, "changed_by_id": by}
            )
        elif option.key not in left_alone:
            Kept.objects.filter(key=option.key).delete()
    if found.after is not None:
        transaction.on_commit(found.after, robust=True)  # beat catches up with a broker down
