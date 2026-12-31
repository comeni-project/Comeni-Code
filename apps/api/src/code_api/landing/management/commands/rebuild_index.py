"""manage.py rebuild_index: follow(source) once (M4.7 spec, M4F.2; M1 part 6 spec, M1P6.2).

The source is --root (with --commit), else the configured one: the GitHub App's main, the
published packages, or CODE_CONTENT_ROOT. --package keeps a package from disk first (self-hosting
part 4, P8). The command adds no logic of its own. Exit 0 when the build is applied (or the
index is already at main's head), 1 when the content is refused (the validator's messages on
stderr; the older content is shown), 2 when it cannot start.
"""

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from code_api.content.services import IndexBuild, keep, refused
from code_api.landing.services import (
    FolderSource,
    GitHubError,
    PackageSource,
    configured_source,
    follow,
)
from code_schema.packages import Package


class Command(BaseCommand):
    help = "Follow the content source once: --root (a folder), else the configured source."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--root", type=Path, help="the content folder")
        parser.add_argument("--commit", default="", help="the content commit, kept on the build")
        parser.add_argument("--package", type=Path, help="a published package to keep and show")

    def _unread(self, version: int) -> None:
        self.stderr.write(f"content {version} cannot be read by this version of Comeni Code")

    def _keep(self, file: Path) -> Package:
        if not isinstance(configured_source(), PackageSource):
            raise CommandError(
                "CA0004 this site shows no published lessons: an operator chooses, in Settings",
                returncode=2,
            )
        if not file.is_file():
            raise CommandError(f"CA0005 {file} is not a file", returncode=2)
        kept = keep(file.read_bytes())
        if kept.package is None:
            raise CommandError(str(kept.problems[0]), returncode=2)
        if kept.newest != kept.package.version:
            self.stdout.write(
                f"content {kept.package.version} is not kept: content {kept.newest} is kept, "
                "which is newer"
            )
        return kept.package

    def handle(self, *args: Any, **options: Any) -> None:
        root: Path | None = options["root"]
        given = None if options["package"] is None else self._keep(options["package"])
        if root is not None and not root.is_dir():
            raise CommandError(f"CA0005 {root} is not a folder", returncode=2)
        source = FolderSource(root, options["commit"]) if root else configured_source()
        if source is None:
            raise CommandError("CA0004 set CODE_CONTENT_ROOT or pass --root", returncode=2)
        if isinstance(source, FolderSource) and not source.path.is_dir():
            raise CommandError(f"CA0005 {source.path} is not a folder", returncode=2)
        try:
            done = follow(source, again=True)
        except GitHubError as error:
            # Cannot start: the source could not be read. Never refusal's exit 1 (the final review).
            raise CommandError(f"CA0007 {error}", returncode=2) from error
        build = done.build
        if build is not None and build.outcome == IndexBuild.Outcome.APPLIED:
            named = "" if build.version is None else f"content {build.version}, "
            self.stdout.write(
                f"Applied: {named}{build.node_count} nodes, digest {build.digest[:12]}"
            )
        for tried in done.refused:
            self.stderr.write(f"CA0006 Refused: {len(tried.problems)} problems")
            if tried.version is not None:
                self._unread(tried.version)
            for problem in tried.problems:
                self.stderr.write(problem)
        if given is not None and not done.refused and refused(given.commit):
            self._unread(given.version)  # an earlier round tried it
        elif build is None:
            self.stdout.write(
                "Nothing built: the index is at the source's head, or that head was refused before."
                if not done.skipped
                else "Skipped: another follower is running."
            )
            return
        elif not done.refused:
            return
        # A refusal is an outcome, not a misuse: exit 1 without CommandError's prefix.
        raise SystemExit(1)
