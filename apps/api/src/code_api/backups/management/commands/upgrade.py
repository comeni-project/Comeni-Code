"""manage.py upgrade STEP: the parts of `./site upgrade` that need the database (self-hosting
part 9, U3). `ops/site/site` runs them in order, `check` and `copy` with the new release's image."""

from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from code_api.backups import _restore, _upgrade
from code_api.backups._restore import CannotRestore
from code_api.config import volume

STEPS = ("check", "copy", "confirm", "tidy", "state")


class Command(BaseCommand):
    help = "One step of an upgrade: ./site upgrade ARCHIVE runs them all."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("step", choices=STEPS)
        parser.add_argument("--data", type=Path, default=Path("/var/lib/code/database"))
        parser.add_argument("--package", type=Path, default=Path("/site/content.tar.gz"))

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            getattr(self, f"_{options['step']}")(options)
        except CannotRestore as why:
            raise CommandError(str(why)) from None

    def _check(self, options: dict[str, Any]) -> None:
        now = _upgrade.refuse_early(options["data"])
        self.stdout.write(f"From release {now} to release {settings.CODE_RELEASE}.")

    def _copy(self, options: dict[str, Any]) -> None:
        _upgrade.copy(options["package"], options["data"])
        self.stdout.write("The copy of the database is ready.")

    def _confirm(self, options: dict[str, Any]) -> None:
        _upgrade.confirm()

    def _tidy(self, options: dict[str, Any]) -> None:
        _upgrade.tidy()

    def _state(self, options: dict[str, Any]) -> None:
        """Whether one release has the site: this one, which could not run this without."""
        held = volume.databases(_restore.folder())
        self.stdout.write("settled" if len(held) == 1 else "unfinished")
