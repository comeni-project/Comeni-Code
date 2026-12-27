"""Every content class Pydantic reads is closed (#579): a key it does not have is refused at any
depth. Collected here by a walk that keeps each type it meets, so none is missed."""

import typing
from dataclasses import is_dataclass

import code_schema
from code_api import codec
from code_schema import edits
from code_schema.provenance import Binding


def reachable() -> list[type]:
    found: list[type] = []
    kept: list[object] = []
    waiting: list[object] = [getattr(code_schema, n, None) for n in code_schema.__all__]
    waiting += [getattr(edits, n) for n in dir(edits)]
    while waiting:
        kind = waiting.pop()
        if any(kind is seen for seen in kept):
            continue
        kept.append(kind)
        waiting += list(typing.get_args(kind))
        if not isinstance(kind, type) or not kind.__module__.startswith(codec._OURS):  # noqa: SLF001
            continue
        if is_dataclass(kind):
            found.append(kind)
            waiting += list(typing.get_type_hints(kind).values())
        waiting += kind.__subclasses__()
    return found


def test_every_content_class_is_closed() -> None:
    kinds = reachable()
    assert Binding in kinds
    open_ = [
        k.__qualname__
        for k in kinds
        if getattr(k, "__pydantic_config__", {}).get("extra") != "forbid"
    ]
    assert open_ == []
