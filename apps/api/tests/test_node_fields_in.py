"""The API's Studio shapes of a node's own fields are one schema, held to the record (part 8)."""

from code_api.content.schemas import NodeFieldsSchema
from code_api.drafts.api import NewNodeIn
from code_api.drafts.schemas import DraftNodeOut
from code_api.review.schemas import ReviewFieldsOut
from code_schema.node import CORE_FIELDS, Level, NodeFields


def test_the_shape_names_exactly_the_core() -> None:
    assert tuple(NodeFieldsSchema.model_fields) == CORE_FIELDS


def test_each_studio_shape_takes_it() -> None:
    for shape in (DraftNodeOut, NewNodeIn, ReviewFieldsOut):
        assert issubclass(shape, NodeFieldsSchema), shape.__name__


def test_it_reads_a_node_and_makes_the_record() -> None:
    record = NodeFields(
        title="T", claim="A claim.", region="biology", level=Level.FOUNDATIONS, minutes=5
    )
    assert NodeFieldsSchema.model_validate(record, from_attributes=True).record() == record
