"""manage.py backup: set backups up, then make one and read it back (self-hosting part 8, B4). Asked
for again, it does the last part. Exit 0 only when the copy was read back."""

import time
from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from code_api.backups import _copies, _restic
from code_api.backups.models import Backups

SET = """Say in .env where backups go, then: docker compose up -d --wait
  CODE_BACKUPS=folder          the folder `backups` beside compose.yaml: a disk or share of yours,
                               not this server's own disk
  CODE_BACKUPS=s3:https://…    or another address: env.example says which"""


class Command(BaseCommand):
    help = "Set up this site's backups, make one now and read it back."

    def handle(self, *args: Any, **options: Any) -> None:
        if settings.CODE_CLOSED:
            raise CommandError("This site is not open yet. Open it first: ./site open")
        if _restic.where() is None:
            raise CommandError(SET)
        row = Backups.row()
        if not row.set_up:
            self._set_up(row)
        else:
            self._still_there()
        self.stdout.write("Making a copy, and reading it back …")
        while (made := _copies.make(whole=True)) is None:
            time.sleep(5)  # the hourly one is at it; this one follows
        row = made
        for failed in (row.copy_failed, row.read_failed, row.delete_failed):
            if failed:
                raise CommandError(failed)
        if row.another_at:
            raise CommandError("Another site writes its backups to the same place.")
        self.stdout.write("Done. A copy is made every hour from now on.")

    def _set_up(self, row: Backups) -> None:
        key = settings.CODE_RECOVERY_KEY
        if not key:
            raise CommandError("This is not a site installed from a release.")
        self.stdout.write(
            "Copies are encrypted. This key opens them, and nothing else does:\n\n"
            f"    {key}\n\n"
            "Keep it, and a copy of .env, somewhere that is not this server. If both are lost with "
            "the server,\nso are the backups: nobody can open them for you.\n"
        )
        if input("Its last four characters, once you have kept it: ").strip() != key[-4:]:
            raise CommandError("Those are not its last four characters. Nothing was set up.")
        if self._empty():
            self._begin()
        row.set_up = True
        row.save(update_fields=["set_up"])

    def _still_there(self) -> None:
        """A new disk, or a new address, is begun only when a person says it is one."""
        if not self._empty():
            return
        self.stdout.write(
            "There are no copies there. If a disk or share should be mounted, mount it first."
        )
        if input("To begin again in this empty place, type new: ").strip() != "new":
            raise CommandError("Nothing was begun: the disk or share may not be mounted.")
        self._begin()

    def _empty(self) -> bool:
        try:
            _restic.copies()
        except _restic.Failed as why:
            if why.code == _restic.NO_REPOSITORY:
                return True
            raise CommandError(str(why)) from None
        return False

    def _begin(self) -> None:
        try:
            _restic.make_repository()
        except _restic.Failed as why:
            raise CommandError(str(why)) from None
