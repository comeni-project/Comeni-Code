"""One correct way to write a node (spec M1P1.6, M1P2.6).

Landing generates these files, so the writer is canonical: fixed field order, block style, no key
sorting, no folding, lists indented under their key. Comments are not preserved — node.yaml is not
a place to leave a note.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from code_schema.exam import EXAM_FIELD, EXAM_FILE, ExamQuestion
from code_schema.figures import FIGURE_FOLDER, figure_texts
from code_schema.images import IMAGE_FIELD, ImageRecord
from code_schema.links import Link
from code_schema.node import BODY_FILE, NODE_FILE, SCHEMA, Node
from code_schema.problem_file import PROBLEM_FILE
from code_schema.provenance import PROVENANCE_FILE, write_provenance
from code_schema.questions import (
    TRY_FIELD,
    Answer,
    ChoiceAnswer,
    FigureAnswer,
    NumberAnswer,
    Option,
    OrderAnswer,
    SequenceAnswer,
    TryQuestion,
    Varied,
)
from code_schema.resources import RESOURCE_FIELD, Resource
from code_schema.variants import VARIANTS

# PyYAML folds long strings at 80 columns by default; a claim or a reason must stay on one line.
_NO_FOLDING = 1_000_000

# The YAML key and the Node attribute, in the order they are written.
_LINKS = (("needs", "needs"), ("goes-deeper", "goes_deeper"), ("related", "related"))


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


def _option(option: Option) -> dict[str, object]:
    written: dict[str, object] = (
        {"text": option.text} if option.figure is None else {"figure": option.figure}
    )
    if option.right:
        written["right"] = True
    if option.misconception:
        written["misconception"] = option.misconception
    if option.plain:
        written["plain"] = True
    return written


def _answer(answer: Answer) -> dict[str, object]:
    """The answer's fields, in the spec's order (M3P1.3, M4Q.3), whichever pool asks it (M4E.2)."""
    match answer:
        case ChoiceAnswer(options=options):
            return {"options": [_option(option) for option in options]}
        case NumberAnswer(value=value, unit=unit, tolerance=tolerance):
            written: dict[str, object] = {"answer": value}
            if unit:
                written["unit"] = unit
            if tolerance is not None:
                written["tolerance"] = tolerance
            return written
        case SequenceAnswer(value=text, accept=accept, exact=exact):
            typed: dict[str, object] = {"answer": text}
            if accept:
                typed["accept"] = list(accept)
            if exact:
                typed["exact"] = True
            return typed
        case OrderAnswer(steps=steps):
            return {"steps": list(steps)}
        case FigureAnswer():
            return {}  # a try names its figure, an exam stem places it (M6FA.3)
        case Varied(kit=kit, params=params):
            return {VARIANTS: {"kit": kit, "params": dict(params)}}


def _question(question: TryQuestion) -> dict[str, object]:
    """The spec's field order (M3P1.3); nothing empty is invented."""
    written: dict[str, object] = {"id": question.id, "kind": question.kind, "ask": question.ask}
    if question.figure is not None:
        written["figure"] = question.figure
    written |= _answer(question.answer)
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
    written["stem"] = question.stem
    written |= _answer(question.answer)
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
    for key, attribute in _LINKS:
        links: tuple[Link, ...] = getattr(node, attribute)
        if links:
            fields[key] = [{"node": link.node, "reason": link.reason} for link in links]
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


def write_node_folder(node: Node, folder: Path) -> None:
    """Write node.yaml, body.md, exam.yaml when the node has a pool (spec M4E.8), and figures/.

    The body goes back byte for byte: M1 does not look inside it. A node with no pool removes
    exam.yaml, so write only a node read whole by `read_node`: one from `parse_node` never carries
    its pool, and writing it would delete a reviewed one (#150).
    """
    folder.mkdir(parents=True, exist_ok=True)
    receipt = folder / PROVENANCE_FILE
    if node.provenance is None:
        receipt.unlink(missing_ok=True)
    else:
        receipt.write_text(write_provenance(node.provenance), encoding="utf-8", newline="\n")
    (folder / NODE_FILE).write_text(write_node_yaml(node), encoding="utf-8", newline="\n")
    (folder / BODY_FILE).write_text(node.body, encoding="utf-8", newline="")
    exam = folder / EXAM_FILE
    if node.exam:
        exam.write_text(write_exam_yaml(node), encoding="utf-8", newline="\n")
    else:
        exam.unlink(missing_ok=True)  # a pool removed from the node leaves no stale file
    # The problem as it was written (M6PR.3); none leaves no stale file.
    problem = folder / PROBLEM_FILE
    if node.problem is not None:
        problem.write_text(node.problem.text, encoding="utf-8", newline="")
    else:
        problem.unlink(missing_ok=True)
    # Figures as they were written (M6FG.1); a file the node no longer has is removed.
    figures = folder / FIGURE_FOLDER
    texts = figure_texts(node.figures)
    if texts:
        figures.mkdir(exist_ok=True)
    for name, text in texts.items():
        (figures / name).write_text(text, encoding="utf-8", newline="")
    if figures.is_dir():
        for stale in figures.iterdir():
            if stale.name not in texts:
                stale.unlink()
