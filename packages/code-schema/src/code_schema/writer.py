"""One correct way to write a node (spec M1P1.6, M1P2.6).

Landing generates these files, so the writer is canonical: fixed field order, block style, no key
sorting, no folding, lists indented under their key. Comments are not preserved — node.yaml is not
a place to leave a note.
"""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import cast

import yaml

from code_schema.exam import EXAM_FIELD
from code_schema.files import (
    BODY_FILE,
    EXAM_FILE,
    FIGURE_FOLDER,
    NODE_FILE,
    PROBLEM_FILE,
    PROVENANCE_FILE,
    NodeFiles,
)
from code_schema.images import IMAGE_FIELD
from code_schema.node import CORE_FIELDS, SCHEMA, Node
from code_schema.provenance import write_provenance
from code_schema.questions import TRY_FIELD
from code_schema.resources import RESOURCE_FIELD

# PyYAML folds long strings at 80 columns by default; a claim or a reason must stay on one line.
_NO_FOLDING = 1_000_000


class _IndentedDumper(yaml.SafeDumper):
    """Lists indented under their key (`  - node: …`), as every example in the specs is written.

    PyYAML's default puts the dash at the key's own column. A SafeDumper, so writing stays safe.
    """

    def increase_indent(self, flow: bool = False, indentless: bool = False) -> None:
        return super().increase_indent(flow, False)


def _literal(dumper: yaml.SafeDumper, value: str) -> yaml.ScalarNode:
    """A stem's lines as a literal block (`stem: |`, M4Q.2); a one-line string stays plain."""
    style = "|" if "\n" in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_IndentedDumper.add_representer(str, _literal)


def _dump(fields: dict[str, object]) -> str:
    return str(
        yaml.dump(
            fields,
            Dumper=_IndentedDumper,
            sort_keys=False,
            default_flow_style=False,
            allow_unicode=True,
            width=_NO_FOLDING,
        )
    )


def write_node_yaml(node: Node) -> str:
    """The node's fields in the order the specs fix; each kind of link only when it has any."""
    fields: dict[str, object] = {"schema": SCHEMA}
    for name in CORE_FIELDS:
        value = getattr(node, name)
        fields[name] = value.value if isinstance(value, Enum) else value
    for kind, link in node.links:
        written = cast(list[object], fields.setdefault(kind, []))
        written.append({"node": link.node, "reason": link.reason})
    if node.resources:
        fields[RESOURCE_FIELD] = [resource.written for resource in node.resources]
    if node.images:
        fields[IMAGE_FIELD] = [image.written for image in node.images]
    if node.questions:
        fields[TRY_FIELD] = [question.written for question in node.questions]
    return _dump(fields)


def write_exam_yaml(node: Node) -> str:
    """The node's exam pool, as exam.yaml holds it (spec M4E.1)."""
    return _dump({EXAM_FIELD: [question.written for question in node.exam]})


def node_texts(node: Node) -> dict[str, str]:
    """The node's texts by their path in its folder: those it has, each as written or as the
    canonical writer writes it."""
    texts = {NODE_FILE: write_node_yaml(node), BODY_FILE: node.body}
    if node.exam:
        texts[EXAM_FILE] = write_exam_yaml(node)
    if node.problem is not None:
        texts[PROBLEM_FILE] = node.problem.text
    if node.provenance is not None:
        texts[PROVENANCE_FILE] = write_provenance(node.provenance)
    return texts | {f"{FIGURE_FOLDER}/{figure.name}": figure.text for figure in node.figures}


def write_node_folder(node: Node, folder: Path) -> None:
    """Write the node's texts, and remove those it no longer has; its images are left alone.

    Write only a node read whole by `read_node`: one from `parse_node` never carries its pool, and
    writing it would delete a reviewed one (#150).
    """
    NodeFiles(node_texts(node)).write(folder)
