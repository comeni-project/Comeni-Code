# Releasing

A release is a whole number, two checked images and the archive a site is installed from. It cannot be changed afterwards. The design and its reasons are
in the [releases spec](../superpowers/specs/archive/2026-12-30-self-host-6-releases-design.md).

## Making one

1. Merge what should be in it, and wait until CI is green on `main`.
2. On GitHub: *Actions*, *Release*, *Run workflow*, on `main`. Type what a site's operator should know: something to do
   before or after, or a fix they should not wait for. The box holds one line; a published release's notes can still be
   edited. The list of merged pull requests is added for you.
3. Four jobs run, in about twenty minutes; the third installs the very archive you publish. The release is there when all are green.

**When it stops**

| It says | Do |
|---|---|
| CI has not passed on main | wait for it, or release the newest commit |
| No published lessons | publish a content version first: a site cannot open without lessons |
| cannot be pulled without signing in | make that package public (once, for each image), then *Re-run failed jobs* |
| GitHub would not make it | press the button again: `main`'s workflows changed meanwhile |
| is already published | press the button: an old run was started again |
| can still be changed | turn *immutable releases* on in the repository's settings; this release stays as it is, so make another |

## Rules

- **Never delete a release or its tag.** GitHub does not give a number twice, and sites may be running it.
- **Every release is a pre-release** until upgrades are proved (self-hosting part 9). So GitHub's *latest* finds none: the
  newest is the highest number.
- **A migration in a release is never edited, renamed or removed.** Add a new one. CI checks it
  (`ops/release/migrations.py`).
- **A new package needs a licence we accept.** The build stops and names it; read its licence, then add it to
  `ops/release/licences.json`.

## Settings it needs, once

- *Immutable releases*, on, in the repository's settings.
- Both packages public: `comeni-code-api` and `comeni-code-web`.
