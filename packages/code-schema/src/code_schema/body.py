"""A body, or an exam question's stem, as blocks, and back (spec M4.1.2, M4B).

body.md is Markdown with MyST colon-fence directives at the top level: `:::{name} argument`, its
inside, then `:::`. Each directive is read by its kind of block (`blocks.py`); everything between
directives is one text block, so blocks read and written back give the same text, byte for byte.
Inside a code fence a directive is prose. W5.1's other blocks are refused by name until the phase
that builds them.
"""

import difflib
import re
from collections.abc import Sequence

from code_schema.blocks import Block, TextBlock
from code_schema.fences import code_lines, content
from code_schema.fields import Wrong
from code_schema.math import formula_problems
from code_schema.problems import Problem

_LATER = {
    "claim": "a later phase",
}
_OPEN = re.compile(r"^:::\{([^}]*)\}(?: (.*))?$")
_CLOSE = re.compile(r"^:::\s*$")
_OPTION = re.compile(r"^:[A-Za-z][\w-]*:")
_MARKDOC = re.compile(r"^\s*\{%.*%\}\s*$")
_OLD_TRY = re.compile(r"^\s*\{%\s*try\s+([a-z0-9-]+)\s*%\}\s*$")

Read = tuple[tuple[Block, ...], tuple[int, ...], list[Problem]]


class _Reader:
    """One pass over a body's lines. `at` is the next line to read, counted from 0."""

    def __init__(self, body: str, file: str) -> None:
        self.file = file
        self.lines = body.splitlines(keepends=True)
        self.code = code_lines(self.lines)
        self.at = 0
        self.blocks: list[Block] = []
        self.starts: list[int] = []  # the line each block starts on, counted from 1
        self.problems: list[Problem] = []
        self.text: list[str] = []  # the text block being gathered
        self.text_start = 1

    def problem(self, line: int, wrong: Wrong) -> None:
        self.problems.append(
            Problem(file=self.file, line=line, code=wrong.code, message=wrong.message)
        )

    def keep(self, raw: str, number: int) -> None:
        if not self.text:
            self.text_start = number
        self.text.append(raw)

    def flush(self) -> None:
        if self.text:
            self.blocks.append(TextBlock("".join(self.text)))
            self.starts.append(self.text_start)
            self.text = []

    def read(self) -> bool:
        """Every block; False when a directive is never closed, so the rest cannot be read."""
        while self.at < len(self.lines):
            raw, line, number = self.lines[self.at], content(self.lines[self.at]), self.at + 1
            self.at += 1
            if self.code[number - 1]:
                self.keep(raw, number)
            elif _MARKDOC.match(line):
                self.problem(number, _markdoc(line))
            elif (opened := _OPEN.match(line)) is None:
                self.keep(raw, number)
            else:
                self.flush()
                if not self.directive(opened.group(1), (opened.group(2) or "").strip(), number):
                    return False
        self.flush()
        return True

    def _next(self, pattern: re.Pattern[str], start: int, end: int) -> int | None:
        """The first line from `start` to `end`, outside code, that matches."""
        return next(
            (
                at
                for at in range(start, end)
                if not self.code[at] and pattern.match(content(self.lines[at]))
            ),
            None,
        )

    def directive(self, name: str, argument: str, number: int) -> bool:
        first = self.at
        closing = self._next(_CLOSE, first, len(self.lines))
        if closing is None:
            self.problem(number, Wrong("CS0408", f":::{{{name}}} is never closed with :::"))
            return False
        self.at = closing + 1
        if (nested := self._next(_OPEN, first, closing)) is not None:
            self.problem(nested + 1, Wrong("CS0406", "a directive cannot hold another directive"))
        elif first < closing and _OPTION.match(content(self.lines[first])):
            self.problem(number + 1, Wrong("CS0407", f":::{{{name}}} takes no options"))
        elif (kind := Block.DIRECTIVES.get(name)) is None:
            self.problem(number, _unknown(name))
        else:
            made = kind.read(name, argument, "".join(self.lines[first:closing]))
            if isinstance(made, Wrong):
                self.problem(number, made)
            else:
                self.blocks.append(made)
                self.starts.append(number)
        return True


def _markdoc(line: str) -> Wrong:
    if found := _OLD_TRY.match(line):
        said = f"is written :::{{try}} {found.group(1)} then ::: on the next line"
    else:
        said = "is a Markdoc-style tag; directives are :::{name} fences"
    return Wrong("CS0414", f"{line.strip()} {said}")


def _unknown(name: str) -> Wrong:
    if name in _LATER:
        return Wrong(
            "CS0413", f":::{{{name}}} arrives in {_LATER[name]}; until then it is not read"
        )
    message = f":::{{{name}}} is not a directive this format reads"
    if close := difflib.get_close_matches(name, list(Block.DIRECTIVES), n=1):
        message += f" — did you mean {close[0]}?"
    return Wrong("CS0412", message)


def _first_difference(body: str, written: str) -> tuple[int, str]:
    """The first line where the body and its write-back differ, and why, for CS0415."""
    ours, theirs = body.splitlines(keepends=True), written.splitlines(keepends=True)
    for number, (line, back) in enumerate(zip(ours, theirs, strict=False), start=1):
        if line != back:
            if content(line) == content(back):
                if not line.endswith(("\n", "\r")):
                    return number, f"line {number} needs a line ending after it"
                return number, f"line {number} ends differently from the rest of body.md"
            return number, f"line {number} is written back as `{content(back)}`; write it so"
    number = min(len(ours), len(theirs)) + 1
    return number, f"line {number} is not written back"


def parse_blocks(body: str, *, file: str) -> Read:
    """The body's blocks, the line each starts on, and every problem. Never raises."""
    reader = _Reader(body, file)
    if reader.read():
        if not reader.problems and (written := write_blocks(reader.blocks)) != body:
            at, said = _first_difference(body, written)
            reader.problem(at, Wrong("CS0415", said))
        for block, start in zip(reader.blocks, reader.starts, strict=True):
            # A directive's inside starts on the line after it.
            first = start if isinstance(block, TextBlock) else start + 1
            for offset, tex in block.formulas:
                for code, message in formula_problems(tex):
                    reader.problem(first + offset, Wrong(code, message))
    return tuple(reader.blocks), tuple(reader.starts), reader.problems


def blocks_of(text: str) -> tuple[Block, ...]:
    """The blocks of a text known to be sound: what `write_blocks` wrote, or a drawn stem."""
    return parse_blocks(text, file="")[0]


def write_blocks(blocks: Sequence[Block]) -> str:
    """The body the blocks came from: the inverse of parse_blocks on a body it accepts.

    Blocks carry no line ending of their own, so the one their text already uses is taken — `\\r\\n`
    if any holds one — which keeps a Windows body byte for byte.
    """
    newline = "\r\n" if any("\r\n" in block.text for block in blocks) else "\n"
    return "".join(block.write(newline) for block in blocks)
