"""Rebuild the index from a content folder, all or nothing (spec M1P5.5).

The only code that writes the index. It reads with `read_content`, the call content CI makes, so
the app and CI never disagree about what a valid node is. It does not run git and does not choose
the folder: the caller passes both.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from django.db import connection, transaction

from code_api.content.models import (
    ExamQuestion,
    IndexBuild,
    Link,
    Node,
    NodeFigure,
    NodeImage,
    NodeProblem,
    Provider,
    Question,
    Region,
    Resource,
)
from code_api.content.numbers import number_text
from code_figures import derived
from code_schema import (
    Answer,
    ChoiceAnswer,
    Content,
    FigureAnswer,
    NumberAnswer,
    OrderAnswer,
    SequenceAnswer,
    TryQuestion,
    Varied,
    block_json,
    read_content,
)
from code_schema import (
    ExamQuestion as SchemaExamQuestion,
)
from code_schema.images import IMAGE_FOLDER, sniff
from code_schema.providers import REGISTRY as PROVIDER_REGISTRY
from code_schema.regions import REGISTRY

# Any fixed number: it names the transaction-scoped lock two rebuilds take in turn.
INDEX_LOCK = 5_172_031


def content_digest(root: Path, content: Content) -> str:
    """SHA-256 over the registries and every file inside every node folder, in sorted path order.

    Files outside the nodes (a README, .github/) do not change the index, so they do not change
    the digest. Each file contributes its relative path, its size and its bytes, so no two
    different folders hash alike by moving bytes between files.
    """
    files = [root / name for name in (REGISTRY, PROVIDER_REGISTRY) if (root / name).is_file()]
    for folder in content.folders.values():
        for path in (root / folder).rglob("*"):
            relative = path.relative_to(root)
            if path.is_file() and not any(part.startswith(".") for part in relative.parts):
                files.append(path)
    digest = hashlib.sha256()
    for path in sorted(files, key=lambda path: path.relative_to(root).as_posix()):
        data = path.read_bytes()
        digest.update(path.relative_to(root).as_posix().encode() + b"\0")
        digest.update(len(data).to_bytes(8, "big") + data)
    return digest.hexdigest()


def _region_rows(content: Content) -> list[Region]:
    return [
        Region(id=region.id, name=region.name, position=position)
        for position, region in enumerate(content.regions.values())
    ]


def _node_rows(content: Content) -> list[Node]:
    return [
        Node(
            id=node.id,
            title=node.title,
            claim=node.claim,
            region_id=node.region,
            level=node.level.value,
            minutes=node.minutes,
            blocks=[block_json(block) for block in node.blocks],
            folder=content.folders[node.id],
            provenance=node.provenance,
        )
        for node in content.nodes.values()
    ]


def _link_rows(content: Content) -> list[Link]:
    rows: list[Link] = []
    for node in content.nodes.values():
        for kind, links in (
            (Link.Kind.NEEDS, node.needs),
            (Link.Kind.GOES_DEEPER, node.goes_deeper),
            (Link.Kind.RELATED, node.related),
        ):
            rows.extend(
                Link(
                    source_id=node.id,
                    target_id=link.node,
                    kind=kind,
                    reason=link.reason,
                    position=position,
                )
                for position, link in enumerate(links)
            )
    return rows


def _provider_rows(content: Content) -> list[Provider]:
    return [
        Provider(
            id=provider.id,
            name=provider.name,
            position=position,
            licences=list(provider.licences),
            embed=provider.embed,
            players=list(provider.players),
        )
        for position, provider in enumerate(content.providers.values())
    ]


def _figure_rows(content: Content) -> list[NodeFigure]:
    """Each node's figures: their files' text, and what the page draws from them (M6FG.5)."""
    return [
        NodeFigure(
            node_id=node.id,
            position=position,
            stem=figure.stem,
            text=figure.text,
            component=figure.component,
            alt=figure.alt,
            data=dict(figure.data),
            derived=derived(figure.component, figure.data, figure.interact),
            interact=None if figure.interact is None else dict(figure.interact),
            source=None
            if figure.source is None
            else {"title": figure.source.title, "url": figure.source.url},
        )
        for node in content.nodes.values()
        for position, figure in enumerate(node.figures)
    ]


def _image_rows(root: Path, content: Content) -> list[NodeImage]:
    """Each node's images, their records with their files from the folder (M6IM.3)."""
    rows: list[NodeImage] = []
    for node in content.nodes.values():
        folder = root / content.folders[node.id] / IMAGE_FOLDER
        for position, image in enumerate(node.images):
            data = (folder / image.file).read_bytes()
            rows.append(
                NodeImage(
                    node_id=node.id,
                    position=position,
                    file=image.file,
                    alt=image.alt,
                    author=image.author,
                    source=image.source,
                    licence=image.licence,
                    media_type=sniff(data) or "application/octet-stream",
                    sha256=hashlib.sha256(data).hexdigest(),
                    data=data,
                )
            )
    return rows


def _resource_rows(content: Content) -> list[Resource]:
    return [
        Resource(
            node_id=node.id,
            position=position,
            kind=resource.kind,
            provider_id=resource.provider,
            url=resource.url,
            video=resource.video,
            part=resource.part,
            covers=resource.covers,
            licence=resource.licence,
            display=resource.display,
            level=resource.level.value,
        )
        for node in content.nodes.values()
        for position, resource in enumerate(node.resources)
    ]


def _fill_answer(row: Question | ExamQuestion, answer: Answer, *, exam: bool) -> None:
    """Each kind fills its own columns; a sequence's text sits in `answer` (M4Q.5). Shared by both
    pools; only an exam's options carry a misconception and plain."""
    match answer:
        case ChoiceAnswer(options=options):
            row.options = [
                {"text": option.text, "right": option.right}
                | ({"misconception": option.misconception, "plain": option.plain} if exam else {})
                | ({} if option.figure is None else {"figure": option.figure})
                for option in options
            ]
        case NumberAnswer(value=value, unit=unit, tolerance=tolerance):
            row.answer, row.unit, row.tolerance = number_text(value), unit, number_text(tolerance)
        case SequenceAnswer(value=text, accept=accept, exact=exact):
            row.answer, row.accept, row.exact = text, list(accept), exact
        case OrderAnswer(steps=steps):
            row.steps = list(steps)
        case FigureAnswer(figure=figure, accept=accept):
            row.answer, row.accept = figure, [list(selection) for selection in accept]
        case Varied(kit=kit, params=params):
            assert isinstance(row, ExamQuestion)  # only an exam question varies (M8.6)
            row.variants = json.dumps({"kit": kit, "params": params})


def _question_row(node_id: str, position: int, question: TryQuestion) -> Question:
    """One row for either kind: a choice fills options, a number its answer, unit and tolerance."""
    row = Question(
        node_id=node_id,
        position=position,
        question_id=question.id,
        kind=question.kind,
        ask=question.ask,
        hints=list(question.hints),
        rationale=question.rationale,
        figure=question.figure,
    )
    _fill_answer(row, question.answer, exam=False)
    return row


def _exam_row(node_id: str, position: int, question: SchemaExamQuestion) -> ExamQuestion:
    """A try row's shape without hints, with a title, a claim and a stem of blocks (M4E.5,
    M4Q.5)."""
    row = ExamQuestion(
        node_id=node_id,
        position=position,
        question_id=question.id,
        kind=question.kind,
        title=question.title,
        claim=question.claim,
        stem=[block_json(block) for block in question.blocks],
        level=None if question.level is None else question.level.value,
        rationale=question.rationale,
    )
    _fill_answer(row, question.answer, exam=True)
    return row


def _exam_rows(content: Content) -> list[ExamQuestion]:
    return [
        _exam_row(node.id, position, question)
        for node in content.nodes.values()
        for position, question in enumerate(node.exam)
    ]


def _problem_rows(content: Content) -> list[NodeProblem]:
    """Each node's problem, its sample computed when its folder was read (M6PR.6)."""
    return [
        NodeProblem(
            node_id=node.id,
            text=node.problem.text,
            title=node.problem.title,
            rung=node.problem.rung,
            kit=node.problem.kit,
            sample_dataset=node.problem.sample.dataset.text,
            sample_output=node.problem.sample.answer,
        )
        for node in content.nodes.values()
        if node.problem is not None
    ]


def _question_rows(content: Content) -> list[Question]:
    return [
        _question_row(node.id, position, question)
        for node in content.nodes.values()
        for position, question in enumerate(node.questions)
    ]


def rebuild_index(root: Path, *, commit: str = "", source: str = "") -> IndexBuild:
    """Replace the index with `root`'s content, or change nothing and record why.

    A refusal is an outcome, returned; only an unexpected failure while applying raises, after
    the transaction has rolled back and left the old index standing.
    """
    content = read_content(root)
    digest = content_digest(root, content)
    if content.errors:
        return IndexBuild.objects.create(
            outcome=IndexBuild.Outcome.REFUSED,
            digest=digest,
            commit=commit,
            source=source,
            node_count=len(content.folders),
            problems=[str(problem) for problem in content.errors],
        )
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [INDEX_LOCK])
        Link.objects.all().delete()
        Question.objects.all().delete()
        ExamQuestion.objects.all().delete()
        Resource.objects.all().delete()
        NodeImage.objects.all().delete()
        NodeFigure.objects.all().delete()
        NodeProblem.objects.all().delete()
        Node.objects.all().delete()
        Region.objects.all().delete()
        Provider.objects.all().delete()
        Region.objects.bulk_create(_region_rows(content))
        Provider.objects.bulk_create(_provider_rows(content))
        Node.objects.bulk_create(_node_rows(content))
        Link.objects.bulk_create(_link_rows(content))
        Resource.objects.bulk_create(_resource_rows(content))
        NodeImage.objects.bulk_create(_image_rows(root, content))
        NodeFigure.objects.bulk_create(_figure_rows(content))
        NodeProblem.objects.bulk_create(_problem_rows(content))
        Question.objects.bulk_create(_question_rows(content))
        ExamQuestion.objects.bulk_create(_exam_rows(content))
        return IndexBuild.objects.create(
            outcome=IndexBuild.Outcome.APPLIED,
            digest=digest,
            commit=commit,
            source=source,
            node_count=len(content.nodes),
        )
