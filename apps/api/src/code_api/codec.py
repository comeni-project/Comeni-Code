"""The content format's classes as JSON, and back (one-representation spec, N2): the one codec the
database and the API share. The classes are the schema, and Pydantic reads them as they are."""

from dataclasses import fields
from typing import Any

from pydantic import TypeAdapter

_ADAPTERS: dict[type, TypeAdapter[Any]] = {}


def _adapter(kind: type) -> TypeAdapter[Any]:
    if kind not in _ADAPTERS:
        _ADAPTERS[kind] = TypeAdapter(kind)
    return _ADAPTERS[kind]


def as_json(value: object) -> Any:
    """A class's value as JSON data: what the API sends of it."""
    return _adapter(type(value)).dump_python(value, mode="json", exclude={"origin_mapped"})


def to_text(value: object) -> str:
    """As JSON text: what the index stores."""
    return _adapter(type(value)).dump_json(value, exclude={"origin_mapped"}).decode()


def from_text[T](kind: type[T], text: str) -> T:
    found: T = _adapter(kind).validate_json(text)
    return found


def read[T](kind: type[T], value: object, *, closed: bool = False) -> T:
    """`value` as a `kind`; `closed`, refusing a key the class does not have, as a reply from a
    model is read. Raises ValueError for what is not one."""
    if closed and isinstance(value, dict):
        unknown = set(value) - {each.name for each in fields(kind)}  # type: ignore[arg-type]
        if unknown:
            raise ValueError(f"no field {', '.join(sorted(unknown))}")
    found: T = _adapter(kind).validate_python(value)
    return found
