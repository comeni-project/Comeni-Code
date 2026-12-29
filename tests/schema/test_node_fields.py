"""A node's own fields are one record (second audit, part 8, R1): every list of them is derived."""

from dataclasses import fields as dataclass_fields

from code_schema import Level, Node
from code_schema.node import CORE_FIELDS, LINK_FIELDS, NodeFields, fields


def test_the_core_is_the_record_s_fields() -> None:
    assert CORE_FIELDS == ("title", "claim", "region", "level", "minutes")
    assert tuple(field.name for field in dataclass_fields(NodeFields)) == CORE_FIELDS
    assert issubclass(Node, NodeFields)


def test_the_specs_check_exactly_the_core_after_the_schema() -> None:
    assert tuple(spec.name for spec in fields(())) == ("schema", *CORE_FIELDS)


def test_the_link_fields_follow_the_link_kinds() -> None:
    assert LINK_FIELDS == ("needs", "goes_deeper", "related")


def test_a_spec_reads_its_value() -> None:
    read = {spec.name: spec.read for spec in fields(())}
    assert read["level"]("foundations") is Level.FOUNDATIONS
    assert read["minutes"](5) == 5


def test_the_edit_that_sets_fields_names_exactly_the_core() -> None:
    from code_schema.edits import SetFields

    named = tuple(field.name for field in dataclass_fields(SetFields) if field.name != "kind")
    assert named == CORE_FIELDS
