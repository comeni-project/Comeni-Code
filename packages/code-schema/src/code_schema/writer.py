"""One correct way to write a node (spec M1P1.6, M1P2.6).

Landing generates these files, so the writer is canonical: fixed field order, block style, no key
sorting, no folding, lists indented under their key. Comments are not preserved — node.yaml is not
a place to leave a note.
"""

from __future__ import annotations

from pathlib import Path
from typing import cast

import yaml

from code_schema.exam import EXAM_FIELD, ExamQuestion
from code_schema.files import (
    BODY_FILE,
    EXAM_FILE,
    FIGURE_FOLDER,
    NODE_FILE,
    PROBLEM_FILE,
    PROVENANCE_FILE,
    NodeFiles,
)
from code_schema.images import IMAGE_FIELD, ImageRecord
from code_schema.node import SCHEMA, Node
from code_schema.provenance import write_provenance
from code_schema.questions import TRY_FIELD, TryQuestion
from code_schema.resources import RESOURCE_FIELD, Resource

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


def _image(image: ImageRecord) -> dict[str, object]:
    written: dict[str, object] = {"file": image.file, "alt": image.alt, "author": image.author}
    if image.source is not None:
        written["source"] = image.source
    written["licence"] = image.licence
    return written


def _resource(resource: Resource) -> dict[str, object]:
    """The spec's field order (M3P1.2, M3P5.3); video and part only when the author wrote them."""
    written: dict[str, object] = {"kind": resource.kind, "provider": resource.provider}
    written["url"] = resource.url
    if resource.video:
        written["video"] = resource.video
    if resource.part:
        written["part"] = resource.part
    written["covers"] = resource.covers
    written["licence"] = resource.licence
    written["display"] = resource.display
    written["level"] = resource.level.value
    return written


def _question(question: TryQuestion) -> dict[str, object]:
    """The spec's field order (M3P1.3); nothing empty is invented."""
    written: dict[str, object] = {"id": question.id, "kind": question.kind, "ask": question.ask}
    if question.figure is not None:
        written["figure"] = question.figure
    written |= question.answer.written
    written["hints"] = list(question.hints)
    written["rationale"] = question.rationale
    return written


def _exam_question(question: ExamQuestion) -> dict[str, object]:
    """M4Q.2's order: a claim and a level only when the question sets its own."""
    written: dict[str, object] = {"id": question.id, "title": question.title}
    if question.claim:
        written["claim"] = question.claim
    written["kind"] = question.kind
    if question.level is not None:
        written["level"] = question.level.value
    written["stem"] = question.stem_text
    written |= question.answer.written
    written["rationale"] = question.rationale
    return written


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
    fields: dict[str, object] = {
        "schema": SCHEMA,
        "title": node.title,
        "claim": node.claim,
        "region": node.region,
        "level": node.level.value,
        "minutes": node.minutes,
    }
    for kind, link in node.links:
        written = cast(list[object], fields.setdefault(kind, []))
        written.append({"node": link.node, "reason": link.reason})
    if node.resources:
        fields[RESOURCE_FIELD] = [_resource(resource) for resource in node.resources]
    if node.images:
        fields[IMAGE_FIELD] = [_image(image) for image in node.images]
    if node.questions:
        fields[TRY_FIELD] = [_question(question) for question in node.questions]
    return _dump(fields)


def write_exam_yaml(node: Node) -> str:
    """The node's exam pool, as exam.yaml holds it (spec M4E.1)."""
    return _dump({EXAM_FIELD: [_exam_question(question) for question in node.exam]})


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
