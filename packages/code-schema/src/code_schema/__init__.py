"""Comeni Code's node schema (architecture spec R2; M1 parts 1 to 3).

A node on disk is a folder: node.yaml, one body.md and the files they name. The folder's first
name is the id. node.yaml holds the core fields and the node's links, each with a reason. Nothing
here raises: every function returns its value and a list of problems. `read_content` reads a whole
content folder; `code-schema validate` is the command around it.
"""

from __future__ import annotations

from code_schema.answers import (
    Answer,
    ChoiceAnswer,
    FigureAnswer,
    NotAnAnswer,
    NumberAnswer,
    Option,
    OrderAnswer,
    SequenceAnswer,
)
from code_schema.blocks import (
    Block,
    CalloutBlock,
    ExampleBlock,
    FigureBlock,
    ImageBlock,
    MathBlock,
    ProblemBlock,
    SequenceBlock,
    TextBlock,
    TryBlock,
)
from code_schema.body import blocks_of, parse_blocks, write_blocks
from code_schema.content import Content, read_content
from code_schema.diagnostics import Diagnostic, UnknownDiagnostic, diagnostic
from code_schema.exam import ExamQuestion
from code_schema.figures import FigureFile, FigureSource
from code_schema.files import NodeFiles
from code_schema.images import ImageRecord
from code_schema.links import Link
from code_schema.node import Level, Node, parse_node, parse_node_files, read_node
from code_schema.problems import Problem
from code_schema.providers import Provider, parse_providers, read_providers
from code_schema.questions import TryQuestion
from code_schema.refs import (
    BlockRef,
    ExamRef,
    FigureRef,
    ItemRef,
    NodeRef,
    ProblemRef,
    RefError,
    ResourceRef,
    TryRef,
)
from code_schema.regions import Region, parse_regions, read_regions
from code_schema.resources import Resource
from code_schema.variants import Varied
from code_schema.writer import node_texts, write_node_folder, write_node_yaml

__all__ = [
    "Answer",
    "Block",
    "CalloutBlock",
    "ChoiceAnswer",
    "Content",
    "Diagnostic",
    "ExamQuestion",
    "FigureAnswer",
    "Level",
    "Link",
    "Node",
    "NodeFiles",
    "NotAnAnswer",
    "NumberAnswer",
    "OrderAnswer",
    "Option",
    "Problem",
    "ProblemBlock",
    "Provider",
    "Region",
    "Resource",
    "SequenceAnswer",
    "SequenceBlock",
    "MathBlock",
    "ExampleBlock",
    "FigureBlock",
    "FigureFile",
    "FigureSource",
    "ImageBlock",
    "ImageRecord",
    "ItemRef",
    "RefError",
    "BlockRef",
    "ExamRef",
    "FigureRef",
    "NodeRef",
    "ProblemRef",
    "ResourceRef",
    "TryRef",
    "TextBlock",
    "TryBlock",
    "TryQuestion",
    "Varied",
    "UnknownDiagnostic",
    "diagnostic",
    "node_texts",
    "blocks_of",
    "parse_blocks",
    "parse_node",
    "parse_node_files",
    "parse_providers",
    "parse_regions",
    "read_content",
    "read_node",
    "read_providers",
    "read_regions",
    "write_blocks",
    "write_node_folder",
    "write_node_yaml",
]
