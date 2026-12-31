"""manage.py restore [--undo]: a backup beside the live site, then in its place, closed
(self-hosting part 8, B7). `./site restore` runs it, and starts the site again after it."""

import sys
from getpass import getpass
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser

from code_api.backups import _restic, _restore
from code_api.backups._restic import Copy, Failed
from code_api.backups._restore import CannotRestore
from code_api.config import volume

LATEST = 6  # hourly ones shown; before them, the last of each day


class Command(BaseCommand):
    help = "Put a backup in the place of what is live. The site is then closed until it is opened."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--undo", action="store_true", help="go back to what was live before")
        parser.add_argument("--data", type=Path, default=Path("/var/lib/code/database"))

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            _restore.refuse_while_upgrading()
            if options["undo"]:
                self._undo()
            else:
                self._restore(options["data"])
        except (CannotRestore, Failed) as why:
            raise CommandError(f"{why}\nNothing has changed.") from None

    def _undo(self) -> None:
        # Said and no failure: asked for twice, the site may still have to be started again.
        if volume.undo(_restore.folder(), settings.CODE_RELEASE) is None:
            self.stdout.write("There is no restored site waiting to be opened.")
            return
        _restore.drop_leftovers()
        self.stdout.write("The site is as it was before the restore.")

    def _restore(self, data: Path) -> None:
        folder = _restore.folder()
        if _restic.where() is None:
            raise CannotRestore("CODE_BACKUPS in .env does not say where the backups are.")
        key, copies = self._copies()
        if not copies:
            raise CannotRestore("There are no copies there.")
        copy = self._chosen(_offered(copies))
        _restore.refuse_early(copy, data)
        self.stdout.write(
            f"\nLive now at {settings.CODE_WEB_ORIGIN}: {_restore.stands() or 'nobody'}."
        )
        self.stdout.write(f"It would be replaced by the copy of {copy.at:%-d %B %Y, %H:%M} UTC.")
        if input("Type restore to go on: ").strip() != "restore":
            raise CannotRestore("You did not type restore.")
        _restore.drop_leftovers()
        name = _restore.fill(copy, key, data)
        self.stdout.write(f"The copy holds {_restore.stands(name)}.")
        volume.switch(
            folder, settings.CODE_RELEASE, name, copied_at=copy.at.isoformat(), recovery_key=key
        )
        self.stdout.write(
            "It is in place, and closed: nobody can use it and it sends nothing.\n"
            "  ./site open            look at its people, and open it\n"
            "  ./site restore --undo  go back to what was live"
        )

    def _copies(self) -> tuple[str, list[Copy]]:
        """The key that opens the copies, this site's own or the one that is typed."""
        own: str = settings.CODE_RECOVERY_KEY or ""
        try:
            return own, _restic.copies(own)
        except Failed as why:
            if why.code != _restic.WRONG_KEY:
                raise
        # Unseen on a terminal; a script may give it on standard input.
        ask = getpass if sys.stdin.isatty() else input
        given = ask("The recovery key: ")
        return given.strip(), _restic.copies(given.strip())

    def _chosen(self, copies: list[Copy]) -> Copy:
        sites = {copy.site for copy in copies}
        for number, copy in enumerate(copies, 1):
            whose = f"  site {copy.site}" if len(sites) > 1 else ""
            self.stdout.write(f"  {number:2}  {copy.at:%-d %B %Y, %H:%M} UTC{whose}")
        if len(sites) > 1:
            self.stdout.write("More than one site wrote these. Choose one by its number.")
            given = input("Which one? ").strip()
        else:
            given = input("Which one? Enter for the newest: ").strip() or "1"
        if not given.isdigit() or not 1 <= int(given) <= len(copies):
            raise CannotRestore("That is not a number in the list.")
        return copies[int(given) - 1]


def _offered(copies: list[Copy]) -> list[Copy]:
    """Of the newest first: the latest hours, then the last of each day before them."""
    days = {copy.at.date(): copy for copy in reversed(copies[LATEST:])}
    return copies[:LATEST] + sorted(days.values(), key=lambda copy: copy.at, reverse=True)
