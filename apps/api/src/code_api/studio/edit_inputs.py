"""What Studio's edits take besides the classes themselves (M4W.4): the revision each is based on.

A question, a block, a link or a resource is sent as the content format's own class; `code-schema`'s
edits settle what the files would compute, such as a figure question's figure (one-representation
spec, N4).
"""

from ninja import Schema

from code_schema import ExamQuestion, Level, Link, Resource, TryQuestion
from code_schema.blocks import AnyBlock


class FieldsIn(Schema):
    revision: int
    title: str | None = None
    claim: str | None = None
    region: str | None = None
    level: Level | None = None
    minutes: int | None = None


class LinksIn(Schema):
    revision: int
    links: list[Link]


class InsertBlockIn(Schema):
    revision: int
    at: int
    block: AnyBlock
    question: TryQuestion | None = None


class UpdateBlockIn(Schema):
    revision: int
    block: AnyBlock
    question: TryQuestion | None = None


class MoveBlockIn(Schema):
    revision: int
    to: int


class ResourcesIn(Schema):
    revision: int
    resources: list[Resource]


class ExamIn(Schema):
    revision: int
    question: ExamQuestion
