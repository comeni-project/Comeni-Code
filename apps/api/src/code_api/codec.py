"""The content format's classes as JSON, and back (one-representation spec, N2): the one codec the
database and the API share. The classes are the schema, and Pydantic reads them as they are."""

import typing
from dataclasses import is_dataclass
from typing import Any

from pydantic import ConfigDict, TypeAdapter

import code_schema
from code_schema import edits

_OURS = ("code_schema", "code_figures", "code_problems")


def _close(kind: object, seen: set[int]) -> None:
    """Make every content class reachable from `kind` closed: a key it does not have is refused,
    at any depth (#579), wherever Pydantic reads it (this codec and the API's request bodies)."""
    if id(kind) in seen:
        return
    seen.add(id(kind))
    for arg in typing.get_args(kind):
        _close(arg, seen)
    if not isinstance(kind, type) or not kind.__module__.startswith(_OURS):
        return
    if is_dataclass(kind):
        kind.__pydantic_config__ = ConfigDict(extra="forbid")  # type: ignore[attr-defined]
        for hint in typing.get_type_hints(kind).values():
            _close(hint, seen)
    for sub in kind.__subclasses__():
        _close(sub, seen)


# Before anything reads one: the format's public classes and its edits, and all they hold.
_closed: set[int] = set()
for _name in (*code_schema.__all__, *dir(edits)):
    _close(getattr(code_schema, _name, None) or getattr(edits, _name, None), _closed)

_ADAPTERS: dict[type, TypeAdapter[Any]] = {}


def _adapter(kind: type) -> TypeAdapter[Any]:
    if kind not in _ADAPTERS:
        _ADAPTERS[kind] = TypeAdapter(kind)
    return _ADAPTERS[kind]


def as_json(value: object) -> Any:
    """A class's value as JSON data: what the API sends of it."""
    return _adapter(type(value)).dump_python(value, mode="json")


def to_text(value: object) -> str:
    """As JSON text: what the index stores."""
    return _adapter(type(value)).dump_json(value).decode()


def from_text[T](kind: type[T], text: str) -> T:
    found: T = _adapter(kind).validate_json(text)
    return found


def read[T](kind: type[T], value: object) -> T:
    """`value` as a `kind`, a key the class does not have refused at any depth. Raises ValueError
    for what is not one."""
    found: T = _adapter(kind).validate_python(value)
    return found
