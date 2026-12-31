"""manage.py first_content FILE: a site that follows packages never opens without lessons
(self-hosting part 7, I6). It shows the package its release came with, then the newest this release
can read. Nothing serves the site before it ends well: exit 0 when lessons are shown, though a newer
package was refused; 1 when there are none. A site where lessons are written may be empty."""

from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from code_api import site
from code_api.content.services import IndexBuild, applied, has_lessons, keep
from code_api.landing.services import PackageSource, configured_source, follow


class Command(BaseCommand):
    help = "Show a site's first lessons, or fail."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("package", type=Path, help="the package this release came with")

    def _refused(self, builds: tuple[IndexBuild, ...]) -> None:
        for build in builds:
            self.stderr.write(f"content {build.version} cannot be read by this release")
            for problem in build.problems[:5]:
                self.stderr.write(f"  {problem}")

    def handle(self, *args: Any, **options: Any) -> None:
        if site.authoring():
            self.stdout.write("Lessons are written on this site: it may open empty.")
            if not has_lessons() and configured_source() is None:
                # It showed published ones and has no repository yet: a new release reads what is
                # kept again, or an upgrade would take the lessons away.
                follow(PackageSource(None), wait=True)
            return
        # The release's own is shown before a newer one is asked for: only the newest and the one in
        # use are kept, and a newer one may be unreadable. Also where there are lessons already: a
        # new release reads what is kept again, by its own rules (part 9, U8).
        file: Path = options["package"]
        for problem in keep(file.read_bytes()).problems if file.is_file() else ["not there"]:
            self.stderr.write(f"{file.name}: {problem}")
        self._refused(follow(PackageSource(None), wait=True).refused)
        if not site.closed():  # a restored one asks nobody until it is opened
            source = configured_source()
            assert source is not None
            self._refused(follow(source, wait=True).refused)
        if not has_lessons():
            raise CommandError("There are no lessons to show, so the site does not open.")
        live = applied()
        assert live is not None
        self.stdout.write(f"Content {live.version}: {live.node_count} lessons.")
