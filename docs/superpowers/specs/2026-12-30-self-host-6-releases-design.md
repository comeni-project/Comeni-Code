# Self-hosting, part 6: releases

Part 6 of nine (#630, under #624). It closes gaps 1, 11, 12, 25, 43, 44, 48 and 70 in
[the research](../../notes/research/2026-12-30-self-hosting.md). **Draft, for the operator's approval.**

## Why

Nothing is released. A lab would have to build the app from `main`, whatever `main` is that day. A migration a lab has
already run could be edited afterwards, which has happened twice here, before anyone had a site. And a page left open
across an upgrade breaks: Studio and the charts load their scripts when first needed, and the old ones are gone.

## What it does

A person presses *Run workflow* on `main`. The two images are built, run and checked, then published under the next
number, and a release that nobody can change names them by their fingerprints.

## Decisions

**L1. A release is a whole number**: 1, 2, 3; its tag is `release-7`. The workflow takes the last one and adds one, as
content packages do. Only the latest is supported and every upgrade is one way, so a second or third number would
promise a difference we do not keep.

**L2. The number is said once.** The workflow gives it to both builds. The API holds it as `CODE_RELEASE`, set in its
image, and `/api/me` says it with the site's other facts; the web app holds it in its scripts. A build that was given
none is 0, *development*. The unused `0.0.0` and `0.1.0` in the manifests stay as they are and are never shown.

**L3. A button, not a tag** (`.github/workflows/release.yml`, `workflow_dispatch`, `main` only). A pushed tag starts
nothing (gap 44). It refuses unless `python`, `web` and `stack` passed on that very commit. Three jobs, each on a clean
machine:

1. *Build*, with no right to publish: both images, then `ops/stack-check.sh` against those images, then the images as
   files.
2. *Push*, with the right to publish images and nothing else: those same files, never a second build.
3. *Release*, which first pulls both images by fingerprint **without signing in** (gap 70), and only then makes the
   release. The first run stops here, saying which images must be made public; it is then run again from that job.

**L4. Where and what.** `ghcr.io/comeni-project/comeni-code-api` and `comeni-code-web`, for 64-bit Intel and AMD. The release
carries `release.yaml`: its number, its commit and each image's fingerprint. Part 7's Compose file is made from it. The
notes are GitHub's own list of merged pull requests, under a few lines a person may type when pressing the button.
**Every release is marked pre-release until part 9 proves upgrades.**

**L5. Releases cannot be changed**: GitHub's *immutable releases* is turned on for this repository, as it is for
`comeni-code-packages`. It locks the tag and the files. An image's tag can still be moved, so nothing of ours reads a tag:
installs name the fingerprint.

**L6. A released migration never changes** (gap 25). CI compares every migration in the newest release with the branch's:
one that was edited, renamed or removed fails, naming the file and saying to add a new one. New files are free. It reads
the newest `release-` tag, so the release itself is the record, and there is no list to keep. Before the first release it
passes and says so.

**L7. An open page moves to the new release by itself** (gap 48). `/api/me` is already asked again while a page is used.
When its number differs from the page's own, the next link followed is an ordinary page load. Nothing reloads under
someone who is reading or typing. If a script is missing before that is known, the page loads again, once for each number,
so two images that disagree cannot make it loop. A fresh visit already gets the new page (#617).

**L8. Each image carries its notices** (gap 12), in `/usr/share/licenses/comeni-code/`: our licence, and a `NOTICES` file
made during the build.

- *Web*: the licence text of every package and font that ends up in the bundle, also served at `/licenses.txt` and linked
  from the account menu, since a browser receives those files too.
- *API*: every Python package keeps its licence files where it is installed. Ours, and the one package without a file
  (`tokenizers`), are added.
- *Both*: the system packages, with version and licence, and where the exact source of each is published.

A package with no licence text, or one not on a short list of accepted licences, fails the build. Today that list needs
MIT, BSD, ISC, Apache, PSF, OFL, MPL and the LGPL (`psycopg`, used unmodified as a library), and nothing stricter outside the
system packages.

**L9. `SECURITY.md` says what is supported** (gap 43): the latest release, and where fixes are announced. Telling an
operator inside the app that a release is out is part 7's one notice.

## How it is proved

- **Rehearsed in a throwaway public repository** first, as part 4 was: the whole workflow, twice; a red commit, a branch
  and a pushed tag refused; a first private image stopping at *Release*; both images pulled by a machine not signed in.
- **Migrations**: the check is watched failing on an edited, a renamed and a removed migration, and passing on a new one.
- **An open page**, in a real browser, with two builds behind one address: a tab from the old one opens Studio and a
  chart after the switch; a fresh visit gets the new one; text typed before the switch is still there; two images that
  disagree do not loop.
- **Notices**: a planted package with no licence, and one with a refused licence, each fail the build; `/licenses.txt`
  names every package found in the bundle.
- The images still pass `ops/stack-check.sh` and `ops/address/check.sh`.

## Rejected

- **`1.4.2`-style versions.** They promise that some upgrades are safer than others. Ours are all the same.
- **Releasing on a pushed tag**, as Labs does. Anyone who can push could release, and a rule on tags would be one more
  setting to keep.
- **Building again when publishing.** What is published would not be what was checked.
- **A file of migration fingerprints.** It must be updated by hand after each release, and a pull request that edits a
  migration could edit it too.
- **Keeping old scripts in the new image**, so old tabs go on working. They would also go on calling a changed API.
- **A banner asking people to reload.** They would have to understand it; the next link does it for them.
- **Signing images now.** Our own signature is decided for before the first outside lab (#634), content and app together.
- **ARM machines**: later, as the plan says.

## Risks

- **Whoever controls our GitHub account can publish a release.** The guard is two-factor sign-in until #634.
- **A failed run may leave images without a release.** They do no harm: nothing names them, and the next run takes the
  same number and new fingerprints.
- **The licence list is our reading of the licences, not a lawyer's.**

## What the operator is asked for

Approving this spec does not start any of these; each is asked for when it comes:

1. A throwaway public repository for the rehearsal, and deleting it after.
2. Turning on immutable releases for `Comeni-Code`.
3. Making the two images public after the first run.
4. Pressing the button for release 1.

## Not in this part

The install file and script (7), backups (8), upgrades (9), signatures (#634).
