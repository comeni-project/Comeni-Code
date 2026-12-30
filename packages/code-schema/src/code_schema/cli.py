"""`code-schema validate <content root>` (spec M1P3.5): a thin wrapper around read_content.

GitHub annotations are a flag, not detected: detecting Actions means reading the environment, and
this package does not read the environment.
"""

from __future__ import annotations

import argparse
import sys
import tempfile
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from code_schema.advice import advice
from code_schema.content import Content, read_content
from code_schema.diagnostics import BANDS, DIAGNOSTICS, closest
from code_schema.history import history_problems
from code_schema.packages import Package, read_package, write_package
from code_schema.problems import Problem
from code_schema.reference import render


def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}" + ("" if count == 1 else "s")


def _escape_data(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_property(text: str) -> str:
    return _escape_data(text).replace(":", "%3A").replace(",", "%2C")


def github_line(problem: Problem) -> str:
    """A GitHub workflow command, so the problem shows on its line of the pull request's diff.

    A problem about a folder has no file to annotate, so it carries only its code, as the title
    GitHub shows (spec M4D.4).
    """
    properties: list[str] = []
    if not problem.file.endswith("/"):
        properties.append(f"file={_escape_property(problem.file)}")
        if problem.line is not None:
            properties.append(f"line={problem.line}")
    properties.append(f"title={problem.code}")
    command = "::error" if problem.refuses else "::warning"
    head = f"{command} " + ",".join(properties)
    return f"{head}::{_escape_data(str(problem))}"


def advised(content: Content) -> Content:
    """The content with each node's advice among its problems, in order (M8.2 D6)."""
    found = [
        problem
        for node_id, node in sorted(content.nodes.items())
        for problem in advice(node, where=f"{content.folders[node_id]}/")
    ]
    return replace(
        content, problems=tuple(sorted([*content.problems, *found], key=Problem.sort_key))
    )


def summary(content: Content) -> str:
    """One closing line: how many nodes, and how many problems in how many of them."""
    warnings = len(content.problems) - len(content.errors)
    counted = f", {_plural(warnings, 'warning')}" if warnings else ""
    return _errors_summary(content) + counted


def _errors_summary(content: Content) -> str:
    """How many nodes, and how many errors in how many of them; warnings are counted apart."""
    nodes = _plural(len(content.folders), "node")
    if not content.errors:
        return f"{nodes}, no problems"
    affected = {
        node_id
        for node_id, folder in content.folders.items()
        if any(problem.file.startswith(f"{folder}/") for problem in content.errors)
    }
    problems = _plural(len(content.errors), "problem")
    if not affected:
        return f"{problems} outside the nodes ({nodes})"
    return f"{problems} in {len(affected)} of {nodes}"


def explain(code: str) -> int:
    """Print what a code says, how to fix it and why; 2 when it is not a code (spec M4D.5)."""
    wanted = code.upper()
    if wanted not in DIAGNOSTICS:
        guess = closest(wanted)
        hint = f" — did you mean {guess}?" if guess else ""
        print(f"code-schema: {wanted} is not a code{hint}", file=sys.stderr)
        return 2
    entry = DIAGNOSTICS[wanted]
    print(f"{entry.code} — {entry.says}")
    if entry.retired:
        print(f"Retired {entry.retired}")
    print(f"\nFix: {' '.join(entry.fix.split())}")
    print(f"\nWhy: {' '.join(entry.explanation.split())}")
    return 0


def _version(text: str) -> int:
    version = int(text)
    if version < 1:
        raise argparse.ArgumentTypeError("a version is a whole number from 1")
    return version


def package(root: Path, made: Package, output: Path) -> int:
    """Write the content as a package; 1 when it has a problem or holds no node."""
    content = read_content(root)
    for problem in content.errors:
        print(problem)
    if content.errors or not content.nodes:
        print(f"code-schema: not packaged: {_errors_summary(content)}", file=sys.stderr)
        if not content.nodes:
            print("code-schema: a package with no nodes would empty every site", file=sys.stderr)
        return 1
    try:
        data = write_package(root, made)
    except ValueError as wrong:
        print(f"code-schema: not packaged: {wrong}")
        return 1
    with tempfile.TemporaryDirectory() as into:
        _, problems = read_package(data, Path(into))
    for problem in problems:
        print(problem)
    if problems:
        return 1
    output.write_bytes(data)
    print(f"content {made.version}: {_plural(len(content.nodes), 'node')}, {len(data)} bytes")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """0 no problems, 1 problems, 2 the command was used wrongly."""
    parser = argparse.ArgumentParser(prog="code-schema", description="Comeni Code's node schema.")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="check every node in a content folder")
    validate.add_argument("root", type=Path, help="the content root, which holds regions.yaml")
    validate.add_argument("--format", choices=("text", "github"), default="text")
    validate.add_argument(
        "--since",
        type=Path,
        metavar="OLD",
        help="the content before the change: no id may disappear, nor a name leave names.yaml",
    )
    packing = commands.add_parser("package", help="write a content folder as one published file")
    packing.add_argument("root", type=Path, help="the content root, which holds regions.yaml")
    packing.add_argument("--version", type=_version, required=True, help="a whole number from 1")
    packing.add_argument("--commit", required=True, help="the content's commit, in full")
    packing.add_argument("--output", type=Path, required=True, metavar="FILE")
    explaining = commands.add_parser("explain", help="what a diagnostic code means")
    explaining.add_argument("code", help="a code such as CS0201")
    listing = commands.add_parser("diagnostics", help="write the reference page of every code")
    listing.add_argument("--write", type=Path, required=True, metavar="PATH")
    arguments = parser.parse_args(argv)

    if arguments.command == "explain":
        return explain(arguments.code)
    if arguments.command == "diagnostics":
        arguments.write.write_text(render(DIAGNOSTICS, BANDS), encoding="utf-8")
        return 0

    if arguments.command == "package":
        made = Package(version=arguments.version, commit=arguments.commit)
        return package(arguments.root, made, arguments.output)

    root: Path = arguments.root
    since: Path | None = arguments.since
    for folder in (root, since):
        if folder is not None and not folder.is_dir():
            print(f"code-schema: CS0701 no such folder: {folder}", file=sys.stderr)
            return 2
    content = advised(read_content(root))
    if since is not None:
        found = history_problems(read_content(since), content)
        content = replace(content, problems=(*content.problems, *found))
    for problem in content.problems:
        print(github_line(problem) if arguments.format == "github" else str(problem))
    print(summary(content))
    return 1 if content.errors else 0


def run() -> None:
    """The console script's entry point."""
    sys.exit(main())
