# Self-hosting part 9: upgrade

**Status:** built under the operator's standing approval of 2026-12-31 ("you can merge plan and build until you finish"); what is decided here is listed for them to read.
A fresh review tried the first draft in throwaways, found three ways it lost answers, and proposed the simpler design below. **Issue:** #633, of #624. **Gap:** 60.
**Builds on:** [backup and restore](2026-12-31-self-host-8-backup-design.md), B7 and B8.

**What it is for.** An institution moves its site to a newer release with one command. If that fails, whatever the reason and the moment, the old site is whole and starts again, with every
answer it was given.

## What was tried, in throwaways

| Tried | What happened |
|---|---|
| a database of 303 MB copied by Postgres itself, `CREATE DATABASE … TEMPLATE … STRATEGY file_copy` | 1.4 s, the same rows by checksum |
| the same while a program is connected | refused after 5 s, and says how many sessions there are |
| the server killed while copying, three times | starts again; the live database is whole, no half copy is listed, some stray files stay |
| the disk fills during a `file_copy` | an error; the live database is whole and takes writes |
| the disk fills during a `wal_log`, **Postgres' default** | the server stops, and cannot start until there is room |
| **the disk fills during the migration after it** | at the next checkpoint no database can be opened, the old one neither, until there is room |
| the script killed while a large copy runs | the copy goes on, and until it ends nobody can connect to the old database. With `client_connection_check_interval` it stops at once |
| `docker compose run --rm prepare`, then `docker compose start api`, half way through an upgrade | the **old** program starts, on whatever address the new `prepare` wrote |
| the recorded collation version of the database is older than the system's, as after a new base image | every `CREATE DATABASE` fails, a restore's too |

## Decisions

**U1. One file says which database belongs to which release.** `databases`, in the secrets' volume: `{"8": "code"}`, during an upgrade `{"8": "code", "9": "code_2"}`, after it `{"9": "code_2"}`. It
takes the place of part 8's `database`, which nobody has yet. **A program opens the entry of its own release and has no other.** The settings loader looks it up each time a program starts, so
the rule holds however it is started, and the file with the whole address goes. So the old program can never meet the new database, nor the new program the old one, without any order of steps to keep.

`prepare` says it in words before anything starts: with no entry for this release, *this site's data is of release 8, and this is release 9: ./site upgrade ARCHIVE*, or that a newer release is needed.
An older release that starts takes a newer one's entry away: its copy is out of date from then on. An emptied Postgres volume resets the file; a database without the file is a lost secret, as before.

**U2. Until it is confirmed, the new release is closed** (B8). A site is closed while the file has an entry older than its own, or while part 8's `closed` names its database. It is worked out when a program
starts, not written. The new release starts, migrates, reads its lessons and answers health, but serves nobody, sends nothing and makes no backup. So **nothing a person does can land in a database that
may still be dropped.** An upgrade is then what the plan promised: a restore with another source.

**U3. `./site upgrade ARCHIVE`.** The old script unpacks the archive into `new/` and hands over to the script in it, so a release can repair its own upgrade.

1. *The site runs.* If an upgrade was left unfinished, U5 first. The old file's Postgres is started, should the site be down. The new images are fetched. `prepare --look` runs for the new release and
   for the old, since a rollback must accept the edited `.env` too. It adds missing secrets and changes none. Refused: the same or an older release, a restored site not yet opened, too little room.
2. *The site stops:* everything the old file and the override define, but Postgres and the web server, which goes on showing that the site cannot be reached.
3. A container with a fixed name, so that no other can be at it, ends the sessions left on the old database, copies it, migrates the copy, and shows it the lessons. Then it adds the new release's entry.
4. `before/` keeps the old archive's files, made aside and renamed. The new files take their place, `compose.yaml` last.
5. The new release starts, closed. **It is confirmed** when `/api/health` answers 200, a lesson can be read, and beat still runs without having been restarted. Then the file is written with its entry alone,
   the programs start again, open, and the old database is dropped.

**U4. When a step fails, the old site is started and the message says so.** In 1 nothing had stopped. In 3 the copy is dropped. In 5 `before/` goes back, `compose.yaml` first, and Redis, which both releases
use, starts empty. Services only one of the two has are removed with it (`--remove-orphans`).

**U5. Killed at any moment, the same command begins again.** `before/` is there and the file has two entries: the old files go back, and it starts from step 1 with a new copy. The file has the new release alone:
it was confirmed, and only the end is done again. Until then `docker compose up -d --wait` starts the old site in steps 1 to 4, and in 5 a closed one, whose page says that an upgrade is unfinished. No copy
is ever used twice, so an old one cannot come back.

**U6. Room.** An upgrade asks for **twice** the database and 2 GB, after the images are fetched: a migration may write a table anew. While a copy is filled and migrated, for a restore as well, a file of 512 MB lies in Postgres' volume. On a
failure it is deleted first, which gives a full disk back to the old site.

**U7. The database sorts by a rule that comes with Postgres,** not with the system under it: `builtin`, `C.UTF-8`, set when it is first made. An update of Postgres' image then cannot stop every later restore
and upgrade. It is only free to decide before the first release. Names are still listed as people expect, by asking for that order in the two lists that need it.

**U8. Lessons.** The archive's package is always kept and read on the copy, whether or not the copy already shows some, and nobody is asked over the network. The step fails if this release can show no lessons;
a newer package it cannot read is a notice, as today.

**U9. Going back later is a restore.** Once confirmed, the site is used, and going back could only lose what people do. Release 9 restores what release 8 copied. A site on release 8 again needs its archive
and a copy it made, so the README says to keep the last archive.

**U10. What stays the administrator's.** `.env`, `tls/`, `backups/` and `compose.override.yaml` are never touched, and the override is read in every step. A setting the new release needs is named in step 1.

**U11. What release 1 fixes for good:** how an archive unpacks, how the script in it is called, and the form of `databases`. These are tested hardest. The Compose file's `name`, its volumes and Postgres' major version
stay as in the last release; a test compares them once there is one. Postgres 19 cannot read 18's files, and the release that moves needs its own design.

**U12. The check.** `ops/site/upgrade.sh OLD NEW` installs the old archive and has Ada finish a lesson. The new one always has a planted migration, a service more and one less. Then, one by one: a setting the new
release refuses, a migration that fails, lessons it cannot read, no room, **a disk that fills during the migration**, an open `psql`, an API that never gets healthy, a beat that dies, and the script killed in steps 3, 4 and
5, once with its container left behind and once between the health check and the confirmation. **After each, Ada adds an answer on the old site.** An answer sent while the new release waits is refused, not taken and lost. The upgrade that
succeeds at the end must hold every one of them, and restores a copy the old release made. Every state of `databases`, for an older and a newer release, cut after each write, is a unit test.
*Old* is the last published release once there is one; until then this commit under a lower number.

## What this cannot show before a release exists

Real differences between two releases, and that release 1's own script starts release 2's.

## Rejected

- **The first draft:** three files (`database`, `release`, `upgrade`), a new release open to people before it was confirmed, and `prepare` as the only guard. Confirming was two writes, and a site could run unconfirmed for
  weeks, then lose them.
- **Migrating in place, with a backup first.** Every failure then needs a restore, which closes the site and may be the first anyone tries.
- **`pg_dump` into the new database.** With the site stopped it is only slower.
- **A folder per release.** `.env`, certificates and backups would have to follow, and people would edit the wrong one.
- **Upgrading by itself.** An institution chooses when its site stops for some minutes; Studio says that a release is out.
- **A backup as the first step.** Hourly copies exist, and a storage that is down should not keep a site on a release with a defect.
- **`ALLOW_CONNECTIONS false` while copying.** Killed there, it would leave the old site shut.

## Settled while building

- **A database's name is never used twice.** A restore that was undone left a file that named its database; the next upgrade's copy got the same name, and with it stayed closed. Names now hold the time.
- **When Docker does not say how far an upgrade came, nothing is moved.** Confirmed or not are both possible then, and the old release cannot have a confirmed site back. The same command asks again.
- **One `./site` at a time,** by a lock on the folder that the containers it starts do not hold.
- **Before the files move, the old programs must still be stopped:** someone may have started them during a long migration, and what they took would be missing from the copy.
- **Nobody has to be reading.** With the output closed, the script still starts the old site again.
- **The release it already runs is no error:** the same command, given again after a kill at the very end, ends well.
