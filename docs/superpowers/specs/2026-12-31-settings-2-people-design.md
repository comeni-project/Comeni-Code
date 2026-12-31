# Settings 2: mail, sign-up and GitHub sign-in

**Status:** approved by the operator on 2026-12-31 in conversation, with [part 1](2026-12-31-settings-1-github-design.md). **Issue:** #669, of #667.
**Changes:** S1 to S3 of part 1 (a setting now belongs to a group), and A4 of self-hosting part 5 (an open sign-up without mail no longer stops the start).

## Decisions

**P1. Settings are kept by group.** A mail server's address, port and password mean nothing apart, so a group is checked and saved whole, and **is locked whole**: when its first variable is set in `.env`, every value of it comes
from there. Half from a file and half from the page would be a third configuration nobody wrote. The first setting is the group's switch: emptied, the group is off and forgotten.

**P2. Four kinds of setting:** text, number, one of a few, secret. A secret is sealed, never sent back, and left alone when the page sends none. **It is bound to where it goes:** with another mail server or another
OAuth client, the password must be entered again. Otherwise whoever borrows an operator's session could have it sent to a server of theirs.

**P3. Mail is read at each send** by one backend: the server that is set; else this computer's log, on this computer; else nowhere, as before. *Send a test* mails the operator who presses it, and says in words what the server
answered: cannot be reached, refuses the user, refuses the sender.

**P4. Sign-up is open only when it is set open and mail reaches people.** The page refuses to open it without mail, and to take the mail away while it is open. `.env` may still say *open* with no mail anywhere: the site
then starts, stays closed, and tells operators why. **It is closed unless someone opened it**, on this computer too.

**P5. GitHub sign-in** is a group of `accounts`. allauth asks its adapter for its clients at each request, so ours adds the kept one. The page shows the callback address to paste at GitHub.

**P6. An installed site needs only its address in `.env`.** `CODE_RUN_BY` and `CODE_SIGN_UP` go from the example's required lines; set there, they still win.

## Rejected

- **allauth's own table of clients:** it keeps the secret in the open.
- **The landing App for signing in too:** it is private to its owner, and a lab's people should not have to be asked by the App that writes our lessons.
- **Mail settings one by one,** each saved alone: between two saves mail would be half of each server.

## Tests

The relay of `test_mail.py`, reached with settings from the page; a password not sent to a new server without being typed again; each refusal of P4; sign-in with a kept client through the stubbed GitHub; a locked group.
