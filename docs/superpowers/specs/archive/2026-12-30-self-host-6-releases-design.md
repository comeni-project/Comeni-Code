# Self-hosting, part 6: releases

Part 6 of nine (#630, under #624). It closes gaps 1, 11, 12, 25, 43, 44, 48 and 70 in
[the research](../../../notes/research/2026-12-30-self-hosting.md). **Approved by the operator, 2026-12-31.**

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
image, and puts it in a header on every answer; the web app holds it in its scripts. A build that was given none is 0,
*development*. The unused `0.0.0` and `0.1.0` in the manifests are never shown.

**L3. A button, not a tag** (`.github/workflows/release.yml`, `workflow_dispatch`, `main` only). A pushed tag starts
nothing (gap 44). It refuses unless the CI workflow's own run on `main` passed for that very commit, and otherwise says to
release the newest one. Three jobs, each on a clean machine:

1. *Build*, with no right to publish: both images, then `ops/stack-check.sh` against those images. It hands on the images
   as files, and each one's id.
2. *Push*, with the right to publish images and nothing else: those files, never a second build. It hands on the
   fingerprint the registry gives each.
3. *Release*, which first pulls both by fingerprint **without signing in** (gap 70) and refuses one whose id is not what
   *Build* checked. Only then does it make the release, with **its tag on the run's own commit, never on `main`**, which
   may have moved.

The first run stops at the third job, saying which images must be made public, and only that job is run again. If `main`'s
workflow files changed in between, GitHub refuses the tag; the job then says to press the button again.

**L4. Where and what.** `ghcr.io/comeni-project/comeni-code-api` and `comeni-code-web`, for 64-bit Intel and AMD. The release
carries `release.yaml`: its number, its commit, and the fingerprint of each image a site runs, Postgres and Redis
included. Part 7 makes its Compose file from it, and adds the copy of the content package. The notes are the few lines typed
when pressing the button, then GitHub's list of what was merged since the release before; release 1 has only the lines.

**Every release is marked pre-release until part 9 proves upgrades.** GitHub's own *latest* skips those, so nothing of ours
asks for it: the newest release is the highest `release-N` that is published. The mark can be taken off later.

**L5. Releases cannot be changed**: GitHub's *immutable releases* is turned on for this repository, as it is for
`comeni-code-packages`. It locks the tag and the files. An image's tag can still be moved, so nothing of ours reads a tag:
installs name the fingerprint.

**L6. A released migration never changes** (gap 25). CI asks this repository for its published releases, fetches the newest
one's commit, and compares its migrations with the branch's. One that was edited, renamed or removed fails, naming the
file and saying to add a new one; new files are free. It compares the code, not the layout, so a new version of our
formatter cannot demand what this forbids. If it cannot ask, it fails; only the answer *none yet* passes. The release
itself is the record, and there is no list to keep. A site may skip releases, so old migrations stay.

**L7. An open page moves to the new release by itself** (gap 48). Every answer of the API tells the page the number, so it
knows at the first search, save or lesson after an upgrade. From then on, once a link has been followed, the new page is
loaded afresh from the server. It is never done:

- while something is being saved: it waits for the save;
- where the browser refuses us storage, since the answers are then held only in the page;
- twice for one number in a tab, so two images that disagree cannot make it loop.

So nothing reloads under someone who is reading, typing or taking a self-test. A chart whose script is gone keeps the text it
shows today when it cannot be drawn. Studio's own script is asked for before anything of it is on the page, so there a
failure loads the page again, once, and then says plainly that Studio could not be opened. A fresh visit already gets the new
page (#617).

**This changes the approved plan**, which had the page *offer* a reload. An offer has to be understood, and can be
ignored while the old page goes on calling a changed API.

**L8. Each image carries its notices** (gap 12), in `/usr/share/licenses/comeni-code/`: our licence, and a `NOTICES` file made
during the build.

- *Web*: every package in the bundle with its licence text, as Vite's own licence report gives them. It is also served
  at `/licenses.txt` and linked from the account menu, since a browser receives those packages too.
- *API*: a Python package keeps its licence files where it is installed; the notices name each and where they are.
- *Both*: the system packages, with version, licence, and where the source of each is published.

Two things change so that little is left to do by hand *(found while building)*. **The web image starts from nginx's Debian
image**, whose packages all carry their licences; Alpine's carry none. It is 140 MB larger. **The API image compiles its
database driver** against Debian's own libraries, as its authors prefer for a real site; the ready-made one brings fifteen
libraries with no licence, OpenSSL among them, which Debian's fixes would never reach. A checkout keeps the ready-made one.

**One reviewed file holds what no tool finds**: the accepted licences, the packages whose licence is stated unclearly, and
the notices added by hand. Those are the two fonts and Tailwind, which reach the bundle through the styles;
`remark-math` and `tokenizers`, which ship no licence text; and the API's docs page (Swagger UI, ReDoc). A package that is
neither clear nor in that file fails the build, and so does an entry nothing needs any more.

**L9. `SECURITY.md` says what is supported** (gap 43): the newest release, with a link to the list of them. Telling an operator
inside the app that a release is out is part 7's one notice.

## How it is proved

- **Rehearsed in a throwaway public repository** first, as part 4 was: the whole workflow, twice; a red commit, a branch
  and a pushed tag refused; a private image stopping at *Release*, `main` moving on, and the release still on the commit
  that was built; an image that is not the one checked refused; both pulled by a machine not signed in.
- **Migrations**: the check is watched failing on an edited, a renamed and a removed migration, in a real CI checkout, and
  when it cannot ask; passing on a new file and on a change of layout alone; `release-10` counts as newer than `release-9`.
- **An open page**, in a real browser, with two builds behind one address: a tab from the old one opens Studio and a
  chart after the switch; text typed in a block is saved when a link is followed at once; a half-typed answer survives
  the network failing; with storage refused nothing is reloaded; two images that disagree do not loop.
- **Notices**: a planted package with no licence, and one with a refused licence, each fail the build; the fonts and
  Tailwind are in `/licenses.txt`.
- The published images pass `ops/stack-check.sh`. `ops/address/check.sh` builds its own, on that commit, in CI.

## Rejected

- **`1.4.2`-style versions.** They promise that some upgrades are safer than others. Ours are all the same.
- **Releasing on a pushed tag**, as Labs does. A tag can be pushed by mistake, and for a commit whose checks never ran.
- **Building again when publishing.** What is published would not be what was checked.
- **A file of migration fingerprints.** It must be updated by hand after each release, and a pull request that edits a
  migration could edit it too.
- **Keeping old scripts in the new image**, so old tabs go on working. They would also go on calling a changed API.
- **Asking `/api/me` for the number.** An author can save for an hour without it being asked.
- **The ready-made database driver in the image**, with notices for its fifteen libraries kept by hand.
- **Signing images now.** Our own signature is decided for before the first outside lab (#634), content and app together.
- **ARM machines**: later, as the plan says.

## Risks

- **Whoever can write to this repository can publish.** The guard is two-factor sign-in until #634.
- **A deleted release cannot be made again under its number.** So none is ever deleted; `docs/internals/` says so.
- **A failed run may leave images without a release.** They do no harm: nothing names them, and the next run takes the
  same number and new fingerprints.
- **A Python package with compiled code inside says what its authors say of it.** What they built in, we do not look for.
- **The licence list is our reading of the licences, not a lawyer's.**

## What the operator is asked for

Approving this spec does not start any of these; each is asked for when it comes:

1. A throwaway public repository for the rehearsal, and deleting it after.
2. Turning on immutable releases for `Comeni-Code`.
3. Making the two images public after the first run.
4. Pressing the button for release 1.

## Not in this part

The install file and script (7), backups (8), upgrades (9), signatures (#634).
