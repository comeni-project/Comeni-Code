# Self-hosting part 8: backup and restore

**Status:** built under the operator's standing approval of 2026-12-31 ("you can merge plan and build until you finish"); what is decided here is
listed for them to read. A fresh review tried the first draft in throwaways and changed most of it. **Issue:** #632, of #624. **Gaps:** 24, 38, 56, 58.
The approved design is in [the parts list](../../../notes/journal/2026-12-30-self-hosting-parts.md): restic; hourly; a restored site is closed until an operator has checked
its people; a restore fills a new database beside the live one, and one file then names it.

## What was tried, in throwaways

- **The whole way, streamed**: 259 MB copied in 1.7 s, read back whole in 0.9 s, restored in 2.2 s; an hour's change adds 4 MB. A copy cut short restores nothing, in one
  transaction. A dump that fails leaves no copy. The sessions table came back empty.
- **`restic check` does not notice a damaged file**; reading the data does. Exit codes say why: 10, no repository; 11, locked; 12, the wrong key.
- **`forget` as people usually write it keeps deleted people for months**: it groups by the container's name, which changes, and "30 daily" means the last 30 days *that have copies*. And
  `prune` leaves up to 5% of what was forgotten readable. The options in B5 left none.
- **`docker compose run` starts `migrate` first**, so with a broken database no restore could begin.
- **A copy that fills the disk stops the live Postgres** (part 6): so nothing is written to this disk, and a restore looks for room first.
- **Two long tasks block the worker's heartbeat**, and an address that does not answer is retried for minutes.

## Making copies

**B1. The worker makes them**, hourly, from the beat we have. A new app, `backups`: `_restic.py` is the one place that starts restic, always with a time limit, a fixed `--host` and its own
cache folder; one task; one row that says how it went; the notices; the commands. The API image carries restic and Postgres' own client, from their pinned images, with their notices.

**B2. A copy is the database**, by `pg_dump` straight into restic, uncompressed so that restic stores only what changed. The published lessons are in it.
Left out: **sessions** (gap 56); the site's secrets, so nothing in a stolen copy signs anyone in; certificates and a ChatGPT plan's sign-in, which are asked for again; and `.env`, which says
where the copies are and so must be kept elsewhere anyway. A model's key is in it, sealed with a key that is not: on a new server an operator types it again, and the AI page says so. Each copy is tagged with its release and the database's size.

**B3. Where to is one setting**, `CODE_BACKUPS`:
- `folder`: `./backups` beside the Compose file, which is a disk or share of the institution's. It must exist, and one mounted later is seen (`rslave`).
- a restic address (S3 and what speaks it, Azure, Backblaze, a REST server), with restic's own variables for its credentials, passed on as they are;
- `none`: the institution copies the server its own way.

**B4. It is started by hand, once**: `./site backup`. It prints the recovery key, asks for its last characters back, says to keep it **and `.env`** somewhere else, makes the repository, a copy, and reads it back.
**The hourly run never makes a repository**, so a disk that is not there is a failure and not a new, empty home. `prepare` makes the recovery key. It opens nothing on this server, so its absence is not a lost
secret: `prepare`'s check covers only what opens the database that is there. Else every site from release 1 would stop.

**B5. One hourly task, one at a time**: copy; then, once a day, read back and delete old ones.
- **Read back:** the newest copy, whole, from where it is kept, turned into SQL by `pg_restore` and thrown away: the key, the address, the copy and its format, proved together. And one part in thirty of the rest.
- **Delete:** `forget --group-by '' --keep-within-hourly 48h --keep-within-daily 30d`, `prune --max-unused 0`. **A deleted account is gone from the copies within 31 days**, or later by whatever versions the provider keeps;
  the data sheet says both. Where the destination refuses deletion, which is the best guard against whoever takes over the server, that is said as itself and not as a failed copy.
- **Two sites, one repository:** the last copy's id is remembered. If the newest there is another's, nothing is deleted and a notice says so.

**B6. Failures are notices** (part 7, I8), worked out by the API from dates, so a dead worker shows too: none set up; none for three hours; none read back for two days; old ones not deleted; another site's
copies there. One sentence each, with why and what to do.

## Restoring

**B7. A restore fills, checks and switches; nothing else.** Part 9's upgrade is the same step with another source. `./site restore` runs a service of its own, which needs only `prepare` and Postgres: so it
works when the site is broken, and on a new server before its first start.
1. It lists the copies and takes the newest unless told. It shows what is live (address, people, newest answer) beside the copy's date, and asks.
2. It refuses a copy of a newer release, and a disk without room for the copy's size and 2 GB.
3. It makes a new database, fills it in one transaction, migrates it and says whom it holds. **The site runs all this time.** (Lessons need no check: `content` shows the
   archive's when a copy has none.)
4. It writes `closed`, which names the new database and the one before it, and last `database`, which names it as live. **A site is closed only when both name the same database, so one write decides**: a power cut on
   either side leaves the old site as it was, or the new one, closed. Both are written under `prepare`'s lock, and what programs read is worked out from them by the one function `prepare` uses.
5. The script restarts the site. If anything failed, it was never stopped.

`./site restore --undo` names the one before again and drops the restored one: so a rehearsal on the real server has a way back. A second restore before opening keeps the last *open* one to go back to.
When the database's volume is empty, `prepare` names the first database again; and Postgres' health check asks for no database by name.

**B8. A closed site answers nothing and sends nothing.** Three ways out and in, each with its gate: a middleware answers 503 with a code of its own to everything but health, and the web shows only that the site is being
restored, so no answer is written on a page nobody can sign in to; every task but the heartbeat returns; `content` shows what is kept and asks nobody. `CODE_CLOSED` cannot be typed in `.env`.

**B9. Opening is `./site open`, on the server.** Not on a page: whoever could sign in there is on the older list, a removed operator too. It says when the copy was made and what is undone since. Where the database before it is
still here, it compares the two by id: **whoever deleted their account since is deleted again**, and whoever was deactivated or lost a role is listed. Elsewhere it says to repeat deletions from the institution's own record.
1. It lists everyone who can enter Studio, and the number of learners. An operator the person at the keyboard vouches for must exist: it offers to make one.
2. It deactivates whoever is typed, by a path in `accounts` for the command line, which needs no other operator.
3. It asks for the site's address, which says **this machine is the real one**.
4. It writes a new secret key, which ends every old link and session, saves the recovery key it was given, and removes `closed`. The script restarts the site, the old database is dropped, and a copy is made at once.

**B10. `./site`, a short script** beside the Compose file: `backup`, `restore`, `open`. It calls Compose and our containers, and decides nothing.

**B11. `ops/site/check.sh` proves it**, on every pull request and in a release: a copy is made; its folder is taken away, and a file in it damaged, and each is a notice; a second site is made from nothing but the archive, `.env` and the
recovery key; it is closed; a restore is killed before its last write and the old site is whole; an undo; a person who deleted their account since is gone again; opened, Ada signs in with her password and her finished lesson is there.

## Rejected

- **Copying the settings key, and sealing the models' keys again** (first draft): a second file in each copy, to save typing one key.
- **A new secret key at the switch** (first draft): three writes, and a cut between them leaves neither site.
- **A container with cron and a script**: a second scheduler, and failures nobody sees.
- **Postgres' files, or its log**: minutes lost instead of an hour, for a tool to run and versions that must match.
- **A page for restore**: the site that needs it is the one that is down.
- **Google's storage by its own name**: its credentials are a file. Its S3 address works.

## What it does not promise

Up to an hour is lost, but for answers still in browsers, which come back once their person signs in again (part 2). Without the recovery key nobody can open a copy, and we cannot help. It copies one site; it does not keep two in step.

## Settled while building

- **The lock of a run that was killed is taken away before each copy**, not only before the daily reading: restic never does it by itself, and every later copy would fail. restic takes one
  for dead after half an hour, so at most one or two hourly copies are missed. Reading back takes no lock.
- **Another site is one whose copy is under three hours old.** A rehearsal that made a single copy must not stop deletion for ever.
- **An empty place is begun by a person**, at first or later: `./site backup` asks, the hourly run only says that the copies are not there.
- **The list shows the last six copies, then one a day**, and with copies of two sites it assumes nothing.
- **`open` and `--undo` asked twice are no failure:** the script then still starts the site again, which a dropped connection may have prevented.
- **Models' keys and lessons need nothing on a restore:** an unreadable key is said on the AI page, and `content` shows the archive's lessons when a copy has none.
