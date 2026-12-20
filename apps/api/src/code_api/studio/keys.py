"""A node's review keys (M4.9a spec, M4V.1): what a reviewer gives a verdict on, in reading order.

Pure: a node in, its keys out. M5's scores attach to the same keys. A position counts every body
block, try blocks included; it is stable because a submitted draft is frozen (M4R.3).
"""

from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher

from code_schema import (
    Block,
    ExamQuestion,
    FigureBlock,
    FigureFile,
    ImageBlock,
    ImageRecord,
    Node,
    ProblemBlock,
    Resource,
    TryBlock,
    TryQuestion,
)
from code_schema.figure_answers import option_figures
from code_schema.problem_file import ProblemFile

QUESTIONS = ("try", "exam")


@dataclass(frozen=True)
class Pictured:
    """An image as review sees it: its block, its record and its file's sha256 together, so a new
    file under the same name is a change (M6.3 spec, M6IM.3)."""

    block: ImageBlock
    record: ImageRecord | None
    sha256: str


Content = Node | Block | Pictured | Resource | TryQuestion | ExamQuestion | ProblemFile


@dataclass(frozen=True)
class Key:
    key: str
    kind: str  # node, a block's kind, try, problem, resource or exam
    content: Content
    # The figures the key shows, by their files' text: a figure block's own, a try question's, an
    # exam stem's, and an option's (M6FA.3). A changed file is a changed key, so a verdict does
    # not carry over (M6FG.5).
    figures: tuple[FigureFile, ...] = ()

    @property
    def in_body(self) -> bool:
        """Whether it is a block of the page: matched by what it says, not by a name."""
        return isinstance(self.content, Block | Pictured)


def review_keys(node: Node, shas: Mapping[str, str] | None = None) -> list[Key]:
    """`shas` names each image file's sha256, from the revision the node came from."""
    asked = {question.id: question for question in node.questions}
    records = {record.file: record for record in node.images}
    drawn = {figure.stem: figure for figure in node.figures}

    def shown(*stems: str | None) -> tuple[FigureFile, ...]:
        return tuple(drawn[stem] for stem in stems if stem is not None and stem in drawn)

    keys = [Key("node", "node", node)]
    for at, block in enumerate(node.blocks):
        if isinstance(block, TryBlock):
            question = asked[block.question]
            stems = (question.figure, *option_figures(question.answer))
            keys.append(Key(f"try/{question.id}", "try", question, shown(*stems)))
        elif isinstance(block, ImageBlock):
            sha = (shas or {}).get(block.file, "")
            seen = Pictured(block, records.get(block.file), sha)
            keys.append(Key(f"block/{at}", block.kind, seen))
        elif not isinstance(block, ProblemBlock):
            figures = shown(block.file) if isinstance(block, FigureBlock) else ()
            keys.append(Key(f"block/{at}", block.kind, block, figures))
    # The problem is one key, its file; its block gets none of its own (M6PR.6).
    if node.problem is not None:
        keys.append(Key("problem", "problem", node.problem))
    keys += [Key(f"resource/{at}", "resource", r) for at, r in enumerate(node.resources)]
    keys += [
        Key(
            f"exam/{question.id}",
            "exam",
            question,
            shown(
                *(b.file for b in question.blocks if isinstance(b, FigureBlock)),
                *option_figures(question.answer),
            ),
        )
        for question in node.exam
    ]
    return keys


LABEL_LENGTH = 60
_FIELDS = ("title", "claim", "region", "level", "minutes", "needs", "goes_deeper", "related")


def _cut(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= LABEL_LENGTH else f"{text[: LABEL_LENGTH - 1].rstrip()}…"


def label(key: Key) -> str:
    """A key in a few words, for the review queue (M4.9b spec, M4RS.1)."""
    content = key.content
    if isinstance(content, Node):
        return "Title, claim, level, links"
    if isinstance(content, Pictured):
        return _cut(content.block.label)
    if isinstance(content, Block):
        return _cut(content.label)
    if isinstance(content, TryQuestion):
        return _cut(content.ask)
    if isinstance(content, ExamQuestion):
        return _cut(content.title)
    if isinstance(content, ProblemFile):
        return _cut(f"Problem · {content.title}")
    return f"{content.provider} · {content.kind}"


def same(before: Key, after: Key) -> bool:
    """Whether a matched pair reads the same; `node` compares its fields, not its whole body."""
    if isinstance(before.content, Node) and isinstance(after.content, Node):
        return all(getattr(before.content, f) == getattr(after.content, f) for f in _FIELDS)
    return before.content == after.content and before.figures == after.figures


def _signature(key: Key) -> str:
    content = key.content
    if isinstance(content, Pictured):
        return f"{content.block.signature}\n{content.sha256}"
    if isinstance(content, Block):
        return "\n".join([content.signature, *(figure.text for figure in key.figures)])
    return key.key


def align(before: list[Key], after: list[Key]) -> dict[str, str | None]:
    """Each of `after`'s keys, in reading order, to the `before` key it continues, or None
    (M4.9b spec, M4RS.2). Questions by id, resources by URL, `node` with `node`; body blocks by
    their text, so an inserted block leaves the rest matched, and a block moved unchanged keeps
    its match."""
    found: dict[str, str | None] = {}
    old = [k for k in before if k.in_body]
    new = [k for k in after if k.in_body]
    matcher = SequenceMatcher(
        a=[_signature(k) for k in old], b=[_signature(k) for k in new], autojunk=False
    )
    opcodes = matcher.get_opcodes()
    paired: dict[int, int] = {}  # new index → old index
    for tag, i1, _, j1, j2 in opcodes:
        if tag == "equal":
            paired.update({j: i1 + (j - j1) for j in range(j1, j2)})
    # Then the same text anywhere: a block moved unchanged keeps its match, before any guess by
    # position can take it (#295); identical blocks pair in order.
    loose: dict[str, list[int]] = defaultdict(list)
    for at, key in enumerate(old):
        if at not in paired.values():
            loose[_signature(key)].append(at)
    for at, key in enumerate(new):
        if at not in paired and loose[_signature(key)]:
            paired[at] = loose[_signature(key)].pop(0)
    # Last, an edited block: by position, among what is still unmatched in its replace span.
    taken = set(paired.values())
    for tag, i1, i2, j1, j2 in opcodes:
        if tag != "replace":
            continue
        olds = [at for at in range(i1, i2) if at not in taken]
        for at in (at for at in range(j1, j2) if at not in paired):
            if not olds:
                break
            paired[at] = olds.pop(0)
            taken.add(paired[at])
    for at, key in enumerate(new):
        found[key.key] = old[paired[at]].key if at in paired else None
    urls = {k.content.url: k.key for k in before if isinstance(k.content, Resource)}
    named = {k.key for k in before if not k.in_body and k.kind != "resource"}
    for key in after:
        if isinstance(key.content, Resource):
            found[key.key] = urls.get(key.content.url)
        elif not key.in_body:
            found[key.key] = key.key if key.key in named else None
    return {key.key: found[key.key] for key in after}
