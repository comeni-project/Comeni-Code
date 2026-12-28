"""A node as it is written on disk (spec M1P1.2, M1P1.3).

The folder name is the id; there is no id field. The field set is closed, so a typo is a problem
rather than a silently ignored key — and when a typo matches a missing required field, it is one
problem, not two.
"""

from __future__ import annotations

import difflib
from collections.abc import Collection
from dataclasses import dataclass, replace
from pathlib import Path

from code_schema.blocks import AnyBlock, Block, CalloutBlock, ProblemBlock, TryBlock
from code_schema.body import parse_blocks, write_blocks
from code_schema.exam import Around, ExamQuestion, parse_exam
from code_schema.fields import (
    Spec,
    exactly,
    in_registry,
    one_line,
    one_of,
    one_sentence,
    slug,
    whole_number,
)
from code_schema.figure_answers import figure_answers, placements
from code_schema.figures import FigureFile, figure_problems, parse_figures, stem_ok
from code_schema.files import (
    BODY_FILE,
    EXAM_FILE,
    NEEDED,
    NODE_FILE,
    PROBLEM_FILE,
    PROVENANCE_FILE,
    NodeFiles,
)
from code_schema.images import IMAGE_FIELD, ImageRecord, image_problems, parse_images

# Re-exported: every earlier part imports Level from here (M1P1.3).
from code_schema.levels import Level as Level
from code_schema.links import Link, parse_links
from code_schema.problem_file import ProblemFile, read_problem
from code_schema.problems import Problem
from code_schema.provenance import Provenance, read_provenance
from code_schema.providers import Provider
from code_schema.questions import TRY_FIELD, TryQuestion, parse_questions
from code_schema.resources import RESOURCE_FIELD, Resource, parse_resources
from code_schema.vocabulary import LINK_KINDS, LinkKind
from code_schema.yaml_lines import Lines, load_mapping

SCHEMA = 1
MAX_MINUTES = 600  # one sitting (#175); a larger number is a typo
_EXAM_SPELLINGS = {f"{stem}.{ext}" for stem in ("exam", "exams") for ext in ("yaml", "yml")}


@dataclass(frozen=True)
class Node:
    id: str
    title: str
    claim: str
    region: str
    level: Level
    minutes: int
    blocks: tuple[AnyBlock, ...]  # body.md, read
    needs: tuple[Link, ...] = ()
    goes_deeper: tuple[Link, ...] = ()
    related: tuple[Link, ...] = ()
    resources: tuple[Resource, ...] = ()
    questions: tuple[TryQuestion, ...] = ()
    exam: tuple[ExamQuestion, ...] = ()  # from exam.yaml, beside node.yaml (spec M4E.1)
    images: tuple[ImageRecord, ...] = ()  # each file in images/ and its credit (M6IM.1)
    figures: tuple[FigureFile, ...] = ()  # each file in figures/, read (M6FG.1)
    problem: ProblemFile | None = None  # problem.yaml, placed by one :::{problem} (M6PR.3)

    provenance: Provenance | None = None

    @property
    def links(self) -> list[tuple[LinkKind, Link]]:
        """Every link with its kind, in the order node.yaml writes them."""
        return [
            *(("needs", link) for link in self.needs),
            *(("goes-deeper", link) for link in self.goes_deeper),
            *(("related", link) for link in self.related),
        ]

    @property
    def misconceptions(self) -> set[str]:
        """The titles of its misconception callouts, which a wrong answer may name."""
        return {
            block.title
            for block in self.blocks
            if isinstance(block, CalloutBlock) and block.callout == "misconception"
        }

    @property
    def body(self) -> str:
        """The blocks as body.md holds them."""
        return write_blocks(self.blocks)


def fields(regions: Collection[str]) -> tuple[Spec, ...]:
    """The rows of spec M1P1.3, in the order the writer uses. Part 2 appends its links."""
    return (
        Spec("schema", required=True, check=exactly(SCHEMA)),
        Spec("title", required=True, check=one_line(max_len=80)),
        Spec("claim", required=True, check=one_sentence(max_len=200)),
        Spec(
            "region",
            required=True,
            check=in_registry(regions, noun="region", registry="regions.yaml"),
        ),
        Spec("level", required=True, check=one_of(tuple(Level), noun="level")),
        Spec("minutes", required=True, check=whole_number(minimum=1, maximum=MAX_MINUTES)),
    )


_node_id = slug(noun="node id")


def parse_node(
    node_yaml: str,
    body: str,
    *,
    node_id: str,
    regions: Collection[str],
    file: str,
    providers: dict[str, Provider] | None = None,
) -> tuple[Node | None, list[Problem]]:
    """Never raises. Returns the node only when there is no problem at all."""
    folder = file.rsplit("/", 1)[0] + "/" if "/" in file else ""
    problems: list[Problem] = []

    if (wrong := _node_id(node_id)) is not None:
        problems.append(Problem(file=folder, code=wrong.code, message=wrong.message))
    if not body.strip():
        problems.append(
            Problem(file=f"{folder}{BODY_FILE}", code="CS0401", message="the file is empty")
        )

    data, lines, load_problems = load_mapping(node_yaml, file=file)
    problems += load_problems
    if data is None:
        return None, sorted(problems, key=Problem.sort_key)

    specs = fields(regions)
    names = [*(spec.name for spec in specs), *LINK_KINDS, RESOURCE_FIELD, IMAGE_FIELD, TRY_FIELD]
    required = {spec.name for spec in specs if spec.required}
    absent = [name for name in names if name not in data]
    missing = [name for name in absent if name in required]
    for key in data:
        if key in names:
            continue
        message = f"unknown field `{key}`"
        if close := difflib.get_close_matches(key, absent, n=1):
            message += f" — did you mean `{close[0]}`?"
            absent.remove(close[0])
            if close[0] in missing:
                # A typo of a required field is one mistake, so it is one problem.
                message += f" ({close[0]} is required and missing)"
                missing.remove(close[0])
        problems.append(Problem(file=file, line=lines.get(key), code="CS0004", message=message))
    for name in missing:
        problems.append(
            Problem(file=file, field=name, code="CS0005", message="required field is missing")
        )

    for spec in specs:
        if spec.name in data and (wrong := spec.check(data[spec.name])) is not None:
            problems.append(
                Problem(
                    file=file,
                    field=spec.name,
                    line=lines.get(spec.name),
                    code=wrong.code,
                    message=wrong.message,
                )
            )

    links = _parse_all_links(data, node_id=node_id, lines=lines, file=file, problems=problems)

    resources: tuple[Resource, ...] = ()
    if RESOURCE_FIELD in data:
        resources, resource_problems = parse_resources(
            data[RESOURCE_FIELD], providers=providers, lines=lines, file=file
        )
        problems += resource_problems

    images: tuple[ImageRecord, ...] = ()
    if IMAGE_FIELD in data:
        images, image_record_problems = parse_images(data[IMAGE_FIELD], lines=lines, file=file)
        problems += image_record_problems

    questions: tuple[TryQuestion, ...] = ()
    question_problems: list[Problem] = []
    if TRY_FIELD in data:
        questions, question_problems = parse_questions(data[TRY_FIELD], lines=lines, file=file)
        problems += question_problems
    body_file = f"{folder}{BODY_FILE}"
    blocks, starts, block_problems = parse_blocks(body, file=body_file)
    problems += block_problems
    if not question_problems and not block_problems:
        # A question that did not parse has no placement to check, and one cascade is enough.
        problems += _placement_problems(
            blocks, starts, questions, lines=lines, data=data, file=file, body_file=body_file
        )

    if problems:
        return None, sorted(problems, key=Problem.sort_key)

    title, claim, region, level, minutes = (
        data["title"],
        data["claim"],
        data["region"],
        data["level"],
        data["minutes"],
    )
    # Every check passed, so these hold; the isinstance calls are for the type checker.
    assert isinstance(title, str) and isinstance(claim, str) and isinstance(region, str)
    assert isinstance(level, str) and isinstance(minutes, int)
    return (
        Node(
            id=node_id,
            title=title,
            claim=claim,
            region=region,
            level=Level(level),
            minutes=minutes,
            blocks=blocks,
            needs=links["needs"],
            goes_deeper=links["goes-deeper"],
            related=links["related"],
            resources=resources,
            questions=questions,
            images=images,
        ),
        [],
    )


def _placement_problems(
    blocks: tuple[Block, ...],
    starts: tuple[int, ...],
    questions: tuple[TryQuestion, ...],
    *,
    lines: Lines,
    data: dict[str, object],
    file: str,
    body_file: str,
) -> list[Problem]:
    """A question is asked where its `:::{try}` block is, so the two must match exactly (M4B.3)."""
    problems: list[Problem] = []
    asked = {question.id for question in questions}
    seen: set[str] = set()
    for block, line in zip(blocks, starts, strict=True):
        if not isinstance(block, TryBlock):
            continue
        if block.question not in asked:
            problems.append(
                Problem(
                    file=body_file,
                    line=line,
                    code="CS0403",
                    message=f"`:::{{try}} {block.question}` names no question in {NODE_FILE}",
                )
            )
        elif block.question in seen:
            problems.append(
                Problem(
                    file=body_file,
                    line=line,
                    code="CS0404",
                    message=f"`:::{{try}} {block.question}` appears twice in {BODY_FILE}",
                )
            )
        seen.add(block.question)

    entries = data.get(TRY_FIELD)
    written = entries if isinstance(entries, list) else []
    for question in questions:
        if question.id in seen:
            continue
        entry = next(
            (item for item in written if isinstance(item, dict) and item.get("id") == question.id),
            None,
        )
        problems.append(
            Problem(
                file=file,
                field=TRY_FIELD,
                line=None if entry is None else lines.of(entry, "id"),
                code="CS0405",
                message=f"{question.id} has no :::{{try}} {question.id} in {BODY_FILE}",
            )
        )
    return problems


def _parse_all_links(
    data: dict[str, object], *, node_id: str, lines: Lines, file: str, problems: list[Problem]
) -> dict[str, tuple[Link, ...]]:
    """Each kind's links, and the one rule that spans kinds (spec M1P2.5).

    A node is one kind of neighbour, not two: needs X and related X is before *and* instead of;
    needs X and goes-deeper X is before *and* after.
    """
    parsed: dict[str, tuple[Link, ...]] = {}
    seen: dict[str, tuple[str, int | None]] = {}
    for kind in LINK_KINDS:
        if kind not in data:
            parsed[kind] = ()
            continue
        links, link_lines, link_problems = parse_links(
            data[kind], kind=kind, node_id=node_id, lines=lines, file=file
        )
        problems += link_problems
        parsed[kind] = links
        for link, line in zip(links, link_lines, strict=True):
            if link.node not in seen:
                seen[link.node] = (kind, line)
                continue
            other_kind, other_line = seen[link.node]
            at = "" if other_line is None else f" (line {other_line})"
            problems.append(
                Problem(
                    file=file,
                    field=kind,
                    line=line,
                    code="CS0111",
                    message=(
                        f"{link.node} is also under {other_kind}{at} — "
                        "a node is one kind of neighbour, not two"
                    ),
                )
            )
    return parsed


def read_node(
    folder: Path,
    *,
    regions: Collection[str],
    root: Path | None = None,
    providers: dict[str, Provider] | None = None,
) -> tuple[Node | None, list[Problem]]:
    """Read one node folder (`read_node_files`, without the files it read)."""
    node, problems, _ = read_node_files(folder, regions=regions, root=root, providers=providers)
    return node, problems


def read_node_files(
    folder: Path,
    *,
    regions: Collection[str],
    root: Path | None = None,
    providers: dict[str, Provider] | None = None,
) -> tuple[Node | None, list[Problem], NodeFiles | None]:
    """Read one node folder, and the files it read, which the content reader finds link lines in
    (so each file is read once). The id is the folder's name (spec M1P1.2).

    Paths in messages are relative to `root`, the content root; by default the folder's parent.
    """
    base = folder.parent if root is None else root
    where = f"{folder.relative_to(base).as_posix()}/"
    problems: list[Problem] = []

    nested = sorted(
        found.parent.relative_to(folder).as_posix()
        for found in folder.rglob(NODE_FILE)
        if found.parent != folder
    )
    if nested:
        problems.append(
            Problem(
                file=where,
                code="CS0020",
                message=(
                    f"holds another node ({nested[0]}/{NODE_FILE}); a node folder holds one node"
                ),
            )
        )
    for name in NEEDED:
        if not (folder / name).is_file():
            problems.append(Problem(file=where, code="CS0021", message=f"{name} is missing"))
    if problems:
        return None, problems, None

    files, unread = NodeFiles.read(folder, where=where)
    if any(name not in files.texts for name in NEEDED):
        return None, unread, files
    node, problems = parse_node_files(
        files, node_id=folder.name, regions=regions, providers=providers, where=where
    )
    problems = sorted(
        [*problems, *unread, *_near_misses_of_exam(folder, where)], key=Problem.sort_key
    )
    return (None if any(problem.refuses for problem in problems) else node), problems, files


def parse_node_files(
    files: NodeFiles,
    *,
    node_id: str,
    regions: Collection[str],
    providers: dict[str, Provider] | None,
    where: str,
) -> tuple[Node | None, list[Problem]]:
    """A node from its files, as a folder holds them (M4.4 spec, M4W.3). Never raises.

    `read_node` reads a folder with it, and a draft is read with it, so both are checked by one
    path. `where` is the folder's path, ending in a slash, that each problem's file is named under.
    """
    texts = files.texts
    node, problems = parse_node(
        texts[NODE_FILE],
        texts[BODY_FILE],
        node_id=node_id,
        regions=regions,
        providers=providers,
        file=f"{where}{NODE_FILE}",
    )
    exam: tuple[ExamQuestion, ...] = ()
    if (written := texts.get(EXAM_FILE)) is not None:
        around = (
            None
            if node is None
            else Around(
                level=node.level,
                misconceptions=frozenset(node.misconceptions),
                try_ids=frozenset(question.id for question in node.questions),
            )
        )
        exam, exam_problems = parse_exam(written, file=f"{where}{EXAM_FILE}", around=around)
        problems = [*problems, *exam_problems]
    if node is not None:
        # Placed by the body or by an exam stem, as a stem's image is the node's (M6IM.1).
        stems = [block for question in exam for block in question.stem]
        placed = {file for block in (*node.blocks, *stems) for file in block.images}
        problems += image_problems(
            node.images, files.images, placed, file=f"{where}{NODE_FILE}", where=where
        )
    read, figure_found = parse_figures(files.figures, where=where)
    problems += figure_found
    if node is not None:
        # Placed by the body, an exam stem, a try question's figure or an option (M6FG.1, M6FA.3).
        shown = placements(node.blocks, node.questions, exam)
        # A file refused for its name is not also unplaced: CS1022 says enough.
        stems_of = {name.removesuffix(".yaml") for name in files.figures if name.endswith(".yaml")}
        names = {stem for stem in stems_of if stem_ok(stem)}
        problems += figure_problems(names, shown, file=f"{where}{NODE_FILE}", where=where)
        # A figure that asks a question answers one, and its right selections are computed.
        questions, exam, asked = figure_answers(
            node.blocks, node.questions, exam, read, where=where
        )
        problems += asked
        node = replace(node, questions=questions)
    problem: ProblemFile | None = None
    if node is not None:
        problem, found = _problem(node, texts.get(PROBLEM_FILE), where=where)
        problems += found
    problems.sort(key=Problem.sort_key)
    if node is None or any(problem.refuses for problem in problems):
        return None, problems
    # Only warnings, if anything: the node is kept, and its warnings go with it (spec M4E.4).
    complete = replace(node, exam=exam, figures=read, problem=problem)
    provenance, found = read_provenance(
        texts.get(PROVENANCE_FILE), complete, file=f"{where}{PROVENANCE_FILE}"
    )
    problems += found
    return (None if found else replace(complete, provenance=provenance)), problems


def _problem(
    node: Node, text: str | None, *, where: str
) -> tuple[ProblemFile | None, list[Problem]]:
    """The node's problem and its one block (M6PR.3): the file and the block go together."""
    placed = sum(isinstance(block, ProblemBlock) for block in node.blocks)
    file = f"{where}{PROBLEM_FILE}"
    if placed > 1:
        said = f"the body places the problem {placed} times; a node has one problem"
        return None, [Problem(file=f"{where}{BODY_FILE}", code="CS1109", message=said)]
    if text is None:
        if placed:
            said = f"the body places a problem, but there is no {PROBLEM_FILE}"
            return None, [Problem(file=f"{where}{BODY_FILE}", code="CS1108", message=said)]
        return None, []
    if not placed:
        said = f"{PROBLEM_FILE} is placed by no :::{{problem}} block in the body"
        return None, [Problem(file=file, code="CS1108", message=said)]
    return read_problem(text, file=file, misconceptions=node.misconceptions)


def _near_misses_of_exam(folder: Path, where: str) -> list[Problem]:
    """A spelling of exam.yaml that is not read: otherwise a pool goes missing silently.

    Only the name `exam` or `exams` with a YAML extension, in any case (#150). A fuzzy match would
    refuse ordinary data files such as `edam.yaml` or `team.yaml`, which node folders may hold.
    """
    return [
        Problem(
            file=where,
            code="CS0706",
            message=f"{path.name} is not read — did you mean {EXAM_FILE}?",
        )
        for path in sorted(folder.iterdir())
        if path.is_file() and path.name != EXAM_FILE and path.name.casefold() in _EXAM_SPELLINGS
    ]
