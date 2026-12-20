"""The index as a read model (M4.4 spec, M4W.0, M4W.2): rows back into `code-schema`'s types.

The source of truth is the content repository's files; the index is their projection, and this is
its read side for Studio: a draft starts from `node_from_index`, and a draft's files are checked
with `regions_from_index` and `providers_from_index`, as CI checks the files. It is lossless:
every fixture node reads back byte for byte (tests/test_snapshot.py).
"""

import json

from django.db.models import Prefetch, QuerySet

from code_api.content import models
from code_api.content.numbers import number_from
from code_schema import (
    Answer,
    ChoiceAnswer,
    ExamQuestion,
    FigureAnswer,
    ImageRecord,
    Level,
    Link,
    Node,
    NumberAnswer,
    Option,
    OrderAnswer,
    Provider,
    Region,
    Resource,
    SequenceAnswer,
    TryQuestion,
    Varied,
    block_from_json,
    write_blocks,
)
from code_schema.figures import FigureFile, file_name, read_figure
from code_schema.problem_file import ProblemFile, stored_problem


def regions_from_index() -> dict[str, Region]:
    return {
        row.id: Region(id=row.id, name=row.name)
        for row in models.Region.objects.order_by("position")
    }


def providers_from_index() -> dict[str, Provider]:
    return {
        row.id: Provider(
            id=row.id,
            name=row.name,
            licences=tuple(row.licences),
            embed=row.embed,
            players=tuple(row.players),
        )
        for row in models.Provider.objects.order_by("position")
    }


def _answer(row: models.Question | models.ExamQuestion) -> Answer:
    """A row's answer, by its kind (M4Q.5); a varied question's is its kit and params (M8.6)."""
    if isinstance(row, models.ExamQuestion) and row.variants is not None:
        return Varied(kind=row.kind, **json.loads(row.variants))
    match row.kind:
        case "choice":
            return ChoiceAnswer(
                options=tuple(
                    Option(
                        text=option["text"],
                        right=option["right"],
                        misconception=option.get("misconception", ""),
                        plain=option.get("plain", False),
                        figure=option.get("figure"),
                    )
                    for option in row.options
                )
            )
        case "sequence":
            assert row.answer is not None  # a sequence question always has its answer
            return SequenceAnswer(value=row.answer, accept=tuple(row.accept), exact=row.exact)
        case "order":
            return OrderAnswer(steps=tuple(row.steps))
        case "figure":
            assert row.answer is not None  # a figure question's answer names its figure
            return FigureAnswer(
                figure=row.answer, accept=tuple(tuple(selection) for selection in row.accept)
            )
    value = number_from(row.answer)
    assert value is not None  # a number question always has its answer
    return NumberAnswer(value=value, unit=row.unit, tolerance=number_from(row.tolerance))


def images_from_index(node_id: str) -> dict[str, bytes]:
    """A landed node's image files by name (M6IM.3)."""
    return {
        image.file: bytes(image.data)
        for image in models.NodeImage.objects.filter(node_id=node_id).order_by("position")
    }


def image_shas_from_index(node_id: str) -> dict[str, str]:
    """A landed node's image files by name, as their sha256: what review compares (#354)."""
    return dict(models.NodeImage.objects.filter(node_id=node_id).values_list("file", "sha256"))


def figures_from_index(node_id: str) -> dict[str, str]:
    """A landed node's figure files by name, as their text: what a draft starts from (M6FG.5)."""
    return {
        file_name(stem): text
        for stem, text in models.NodeFigure.objects.filter(node_id=node_id)
        .order_by("position")
        .values_list("stem", "text")
    }


def _figures(row: models.Node) -> tuple[FigureFile, ...]:
    """Read again from their text, so a node from the index equals the node its folder reads."""
    found: list[FigureFile] = []
    for stored in row.figures.all():
        figure, problems = read_figure(stored.stem, stored.text, file=file_name(stored.stem))
        assert figure is not None, problems  # the index holds only figures that read
        found.append(figure)
    return tuple(found)


def _rows() -> QuerySet[models.Node]:
    """Nodes with everything `_node` reads, in a fixed number of queries however many there are."""
    return (
        models.Node.objects.select_related("problem")
        .prefetch_related(
            Prefetch("links_out", models.Link.objects.order_by("kind", "position")),
            Prefetch("resources", models.Resource.objects.order_by("position")),
            Prefetch("images", models.NodeImage.objects.defer("data").order_by("position")),
            Prefetch("questions", models.Question.objects.order_by("position")),
            Prefetch("figures", models.NodeFigure.objects.order_by("position")),
            Prefetch("exam", models.ExamQuestion.objects.order_by("position")),
        )
        .order_by("id")
    )


def node_from_index(node_id: str) -> Node | None:
    """The node as its files hold it, or None when the index has no such node."""
    row = _rows().filter(id=node_id).first()
    return None if row is None else _node(row)


def nodes_from_index() -> tuple[dict[str, Node], dict[str, str]]:
    """Every indexed node, and its folder, by id."""
    rows = list(_rows())
    return {row.id: _node(row) for row in rows}, {row.id: row.folder for row in rows}


def _node(row: models.Node) -> Node:
    links: dict[str, list[Link]] = {kind: [] for kind in models.Link.Kind}
    for link in row.links_out.all():
        links[link.kind].append(Link(node=link.target_id, reason=link.reason))
    return Node(
        id=row.id,
        provenance=row.provenance,
        title=row.title,
        claim=row.claim,
        region=row.region_id,
        level=Level(row.level),
        minutes=row.minutes,
        body=write_blocks([block_from_json(block) for block in row.blocks]),
        needs=tuple(links[models.Link.Kind.NEEDS]),
        goes_deeper=tuple(links[models.Link.Kind.GOES_DEEPER]),
        related=tuple(links[models.Link.Kind.RELATED]),
        resources=tuple(
            Resource(
                kind=resource.kind,
                provider=resource.provider_id,
                url=resource.url,
                covers=resource.covers,
                licence=resource.licence,
                display=resource.display,
                level=Level(resource.level),
                part=resource.part,
                video=resource.video,
            )
            for resource in row.resources.all()
        ),
        images=tuple(
            ImageRecord(
                file=image.file,
                alt=image.alt,
                author=image.author,
                source=image.source,
                licence=image.licence,
            )
            for image in row.images.all()
        ),
        questions=tuple(
            TryQuestion(
                id=question.question_id,
                ask=question.ask,
                answer=_answer(question),
                hints=tuple(question.hints),
                rationale=question.rationale,
                figure=question.figure,
            )
            for question in row.questions.all()
        ),
        figures=_figures(row),
        exam=tuple(exam_question(question) for question in row.exam.all()),
        problem=_problem(row),
    )


def exam_question(row: models.ExamQuestion) -> ExamQuestion:
    return ExamQuestion(
        id=row.question_id,
        title=row.title,
        claim=row.claim,
        stem=write_blocks([block_from_json(block) for block in row.stem]),
        answer=_answer(row),
        level=None if row.level is None else Level(row.level),
        rationale=row.rationale,
    )


def _problem(row: models.Node) -> ProblemFile | None:
    """The stored problem, equal to its folder's while its kit is unchanged."""
    stored: models.NodeProblem | None = getattr(row, "problem", None)
    if stored is None:
        return None
    # As stored, its sample with it: a kit tightened since never makes the index unreadable;
    # a draft's own read says whether it still validates (#420, #173).
    return stored_problem(stored.text, stored.sample_dataset, stored.sample_output)
