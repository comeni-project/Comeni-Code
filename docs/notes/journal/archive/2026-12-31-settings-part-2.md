# 2026-12-31: settings part 2, mail, sign-up and GitHub sign-in

Part 2 of #667 (#669), spec P1–P6. No plan document, as in part 1.

## What was built

- **Settings are kept by group**, checked and saved whole, and locked whole when `.env` sets the group's first variable. The page draws any group from what the API says of it.
- **One mail backend** reads the settings at each send. *Send me a test* says in words what the server answered.
- **Sign-up is open only when it is set open and mail reaches people.** Not set anywhere, it is closed.
- **GitHub sign-in** takes its client from the page through allauth's adapter; allauth's own table would keep the secret in the open.
- **An installed site needs only its address in `.env`.**

## What was learnt

- **A kept password belongs to the server it was given for.** If only the server's name could be changed, whoever borrowed an operator's session could have the password sent to a server of theirs. So it is typed again.
- **Half from a file and half from a page is a third configuration that nobody wrote.** That is why a group is locked whole.
- **Leaving a password alone is also a write.** Two saves at once could pair one server with the other's password; each group is now saved one at a time.
- **A table that was empty meant something.** The last operator could not leave where GitHub was their only way in and was off; "off" was read from a table that is never empty any more.

## Left

- Tried against a mail server in a test, never a real provider's; nor was signing in tried with a real GitHub client.
