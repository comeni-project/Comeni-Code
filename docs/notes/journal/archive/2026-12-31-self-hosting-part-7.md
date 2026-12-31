# 2026-12-31: self-hosting part 7, install

Part 7 of #624 (#631), spec I1–I12. Built natively from its plan, test-first. Also #659.

## What was built

- **One archive** (`ops/site/`): a Compose file, settings to copy, a page of help and the newest lessons. `docker compose up -d --wait` is the install; there is no launcher.
- **`prepare`** makes the secrets, which are never in `.env`, and says in plain words what is wrong with the settings.
- **A site never opens without lessons**: `first_content` shows the ones it came with, then newer ones; health says when there are none.
- **Notices for operators**: a newer release, a content package this release cannot read, lessons that cannot be asked for. In Studio, and a mark on the account menu.
- **`/privacy`**, written from the site's own settings, and `docs/reference/data-sheet.md`.
- **The release installs what it publishes**: a job makes the archive around the pushed images, installs it on a clean machine, and only then is it released.
- nginx listens on IPv6 too, so such visitors no longer share one limit (#659).

## What was learnt

- **`umask 077` on the server hid our files from our own user**: `prepare` and `content` run as root in their containers.
- A Celery task is known only through its app's `services`; a test that calls it directly does not notice.
- **Compose replaces running containers before `prepare` refuses a setting**, so a wrong one takes a site down: settings are checked first with `docker compose run --rm prepare`.
- **The fresh review found eleven things, all fixed.** Most were false sentences about privacy: GitHub's whole profile was kept (now the name and username), sessions with an address outlived
  their deleted account (now deleted with it), and what a model is sent was understated. Two `prepare`s at once could each make a secret, since every container's process is number 1; a lock now holds the second.

## Left

- No release has run on GitHub: it needs published lessons (#324), and the operator's items on #630.
- A real certificate, and a real reboot, have not been seen; CI restarts Docker instead.
