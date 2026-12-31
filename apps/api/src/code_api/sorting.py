"""The order people expect of names: `é` beside `e`, capitals beside small letters. The database's
own order is Postgres' builtin one, by code point, which no update of the system changes
(self-hosting part 9, U7)."""

from django.db.models.functions import Collate


def by_name(field: str = "name") -> Collate:
    return Collate(field, "und-x-icu")
