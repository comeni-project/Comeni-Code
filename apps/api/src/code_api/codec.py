"""The content format's classes as JSON, and back (one-representation spec, N2): the one codec the
database and the API share. The classes are the schema, and Pydantic reads them as they are."""

import hashlib
import json
import typing
from dataclasses import is_dataclass
from typing import Any

from pydantic import ConfigDict, GetCoreSchemaHandler, TypeAdapter
from pydantic_core import core_schema

import code_schema
from code_schema import edits
from code_schema.refs import ItemRef

_OURS = ("code_schema", "code_figures", "code_problems")


def _close(kind: object, seen: list[object]) -> None:
    """Make every content class reachable from `kind` closed: a key it does not have is refused,
    at any depth (#579), wherever Pydantic reads it (this codec and the API's request bodies).
    `seen` holds each type met, alive: an alias `get_type_hints` made is freed at once, and an id
    alone would be given to the next and skip it."""
    if any(kind is met for met in seen):
        return
    seen.append(kind)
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


def _as_text(kind: type, source: object, handler: GetCoreSchemaHandler) -> core_schema.CoreSchema:
    """An item's ref as JSON is its written form (`block/3`), read back by `ItemRef.parse`, so
    provenance is keyed by typed refs in Python and by strings everywhere else (part 8, R3)."""
    text = core_schema.no_info_after_validator_function(ItemRef.parse, core_schema.str_schema())
    return core_schema.json_or_python_schema(
        json_schema=text,
        python_schema=core_schema.union_schema([core_schema.is_instance_schema(ItemRef), text]),
        serialization=core_schema.plain_serializer_function_ser_schema(str),
    )


ItemRef.__get_pydantic_core_schema__ = classmethod(_as_text)  # type: ignore[attr-defined]

# Before anything reads one: the format's public classes and its edits, and all they hold.
_closed: list[object] = []
for _name in (*code_schema.__all__, *dir(edits)):
    _close(getattr(code_schema, _name, None) or getattr(edits, _name, None), _closed)


_ADAPTERS: dict[type, TypeAdapter[Any]] = {}


def _adapter(kind: type) -> TypeAdapter[Any]:
    if kind not in _ADAPTERS:
        _ADAPTERS[kind] = TypeAdapter(kind)
    return _ADAPTERS[kind]


def shape(kind: type) -> str:
    """A short digest of how `kind` is read and written: it changes when any field it holds does."""
    schema = json.dumps(_adapter(kind).json_schema(), sort_keys=True)
    return hashlib.sha256(schema.encode()).hexdigest()[:16]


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
