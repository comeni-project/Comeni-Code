"""manage.py open_site: whoever runs the server looks at a restored site's people, and opens it
(self-hosting part 8, B9). Not a page: who could sign in there is on the older list."""

from datetime import datetime
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from code_api.accounts import services as accounts
from code_api.accounts.services import Role
from code_api.backups import _open, _restore
from code_api.backups._restore import CannotRestore
from code_api.config import volume
from code_api.errors import DomainError


class Command(BaseCommand):
    help = "Check a restored site's people, and open it."

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            _restore.refuse_while_upgrading()
            closed = volume.closed(_restore.folder(), settings.CODE_RELEASE)
        except CannotRestore as why:
            raise CommandError(str(why)) from None
        if closed is None:
            # Said and no failure: asked for twice, it may still have to be started again.
            self.stdout.write("This site is open.")
            return
        made = datetime.fromisoformat(closed.copied_at)
        self.stdout.write(
            f"The copy was made on {made:%-d %B %Y, %H:%M} UTC. What was done to accounts after "
            "that is undone:\npeople added are gone, and those removed, deactivated or given "
            "another role are as they were.\n"
        )
        self._undone(closed.before)
        self._team()
        self._address()
        _open.open_now()
        self.stdout.write("The site is open. Everyone signs in again.")

    def _undone(self, before: str) -> None:
        since = accounts.since(_restore.beside(before))
        if since is None:
            self.stdout.write(
                "The site it replaces is not on this server, so what changed is not known here. "
                "Repeat from your own\nrecord every deletion that was asked for since.\n"
            )
            return
        if since.deleted:
            accounts.delete_again(since.deleted)
            self.stdout.write(f"Deleted again, as they had asked: {len(since.deleted)}.")
        for line in since.changed:
            self.stdout.write(f"  since then, {line}")

    def _team(self) -> None:
        """At least one operator they know, and nobody they do not."""
        while True:
            team = accounts.team()
            self.stdout.write("\nWho can enter Studio:")
            for person in team:
                self.stdout.write(f"  {person.role:9} {person.email}  {person.name}")
            self.stdout.write(f"Learners: {accounts.learners()}\n")
            given = input(
                "An address to deactivate, `new` to add an operator, or Enter when it is right: "
            ).strip()
            if given == "new":
                call_command("createsuperuser")
            elif given:
                self._deactivate(given)
            elif any(person.role == Role.OPERATOR for person in team):
                return
            else:
                self.stdout.write("The site needs an operator: type `new`.")

    def _deactivate(self, email: str) -> None:
        person = accounts.named(email)
        if person is None:
            self.stdout.write(f"Nobody active has the address {email}.")
            return
        try:
            accounts.deactivate_from_the_server(person)
        except DomainError as why:
            self.stdout.write(f"{why} Type `new` to add one.")

    def _address(self) -> None:
        self.stdout.write(
            "\nOpen it only if this is the real site from now on: it will send mail and make the "
            "backups. If the old\nserver still runs, stop it first."
        )
        host = str(settings.CODE_WEB_ORIGIN).split("://", 1)[1]
        if input(f"Type its address, {host}: ").strip().rstrip("/").split("://")[-1] != host:
            raise CommandError("That is not its address. The site stays closed.")
