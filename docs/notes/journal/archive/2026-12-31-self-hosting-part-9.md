# 2026-12-31: self-hosting part 9, upgrade

Part 9 of #624 (#633), spec U1–U12. A trial came first, then the spec, twice reviewed, then the build from its plan.

## What was built

- **`./site upgrade ARCHIVE`**: the new release gets a copy of the database, made by Postgres itself while the site is stopped, and runs closed until it is well. Then one write confirms it, and it opens.
- **`databases`**, one file, says which database belongs to which release. The settings loader opens no other, however a program is started. It took the place of part 8's `database`.
- **The database sorts by Postgres' own rule** (`builtin`, `C.UTF-8`), chosen while no site exists. Names are listed by `code_api/sorting.py`.
- **512 MB are held in Postgres' volume** while a copy is filled, for a restore too, and given back first when it fails.
- **`ops/site/upgrade.sh`** makes an upgrade fail in each way we know. After each, a learner finds all they finished and adds one. CI runs it, and a release does from the one before it.

## What was learnt

- **Postgres' default way to copy a database stops the whole server when the disk fills**; by files, it is an error. When the disk fills later, during the migration, even the old database cannot be opened.
- **The first draft lost answers in three ways**, all from one idea: a new release open to people before it was confirmed. Keeping it closed was simpler, and part 8 had already built that.
- **A copied database with its system's sorting rule cannot be copied again after the base image is updated.** It would have come with some ordinary update, long after release 1.
- **A database's name must never be used twice.** A restore tried and undone left a file that named one, and closed the next release for good. The review found it.
- In a shell script, what happens when nobody reads its output is a case of its own.

## Left

- Two real releases have never been tried, since there are none: the check makes the second out of the first. Release 1's script must start release 2's, so it is tested hardest.
- A site on Postgres 19 needs its own design.
