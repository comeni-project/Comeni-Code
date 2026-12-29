"""A node's own fields, as one record (second audit, part 8, R1): node.yaml holds them after its
schema, and every list of them (the specs, the writer, an edit, provenance, review, the API's
Studio shapes) is derived from `NodeFields`."""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass
from dataclasses import fields as dataclass_fields

from code_schema.fields import (
    Spec,
    exactly,
    in_registry,
    one_line,
    one_of,
    one_sentence,
    whole_number,
)
from code_schema.levels import Level
from code_schema.vocabulary import LINK_KINDS

SCHEMA = 1
MAX_MINUTES = 600  # one sitting (#175); a larger number is a typo


@dataclass(frozen=True, kw_only=True)
class NodeFields:
    """What a node says of itself; a new field is one line here and one spec below."""

    title: str
    claim: str
    region: str
    level: Level
    minutes: int


CORE_FIELDS: tuple[str, ...] = tuple(field.name for field in dataclass_fields(NodeFields))
# A link kind's field on a node: `goes-deeper` in node.yaml, `goes_deeper` in Python.
LINK_FIELDS: tuple[str, ...] = tuple(kind.replace("-", "_") for kind in LINK_KINDS)


def fields(regions: Collection[str]) -> tuple[Spec, ...]:
    """The rows of spec M1P1.3, in the order the writer uses: the schema, then `CORE_FIELDS`."""
    return (
        Spec("schema", required=True, check=exactly(SCHEMA)),
        Spec("title", required=True, check=one_line(max_len=80)),
        Spec("claim", required=True, check=one_sentence(max_len=200)),
        Spec(
            "region",
            required=True,
            check=in_registry(regions, noun="region", registry="regions.yaml"),
        ),
        Spec("level", required=True, check=one_of(tuple(Level), noun="level"), read=Level),
        Spec("minutes", required=True, check=whole_number(minimum=1, maximum=MAX_MINUTES)),
    )
