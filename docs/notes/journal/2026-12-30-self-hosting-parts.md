# Self-hosting: the parts

**What a lab gets.** A few pasted lines on its own Linux server give it Comeni Code at its own address, with our published
nodes, its own accounts and its own data. It backs itself up, upgrades safely, and sends us no data about its people.

**Where things stand.** The operator approved the parts on 2026-12-30; **they are the issue tree #624**. Nothing is built. Four rounds of review shaped it. The fourth
asked for a simpler design wherever one covers every problem, and one reviewer designed from the problems alone, before seeing the plan.
**No reviewer has seen this version**; the new joins are marked *untried*. Gap numbers refer to [the research](../research/2026-12-30-self-hosting.md).

**Decided by the operator (2026-12-30)**
- The first release is **one online lab**: invited adults, email and password, on HTTPS. Offline and institution sign-in come later.
- Learners get **published versions** of content, never the latest `main`.
- Studio offers nothing that cannot land, on an install that follows our content.
- A node keeps a **permanent id**, its **name history**, and a **digest** of each version.

## The first release

| # | Part | Gaps | Done when |
|---|---|---|---|
| 1 | **Hosting repairs** | 3–7, 41, 50, 57, 59, 64, 67, 74, 76 | under a real address the scheme, cookies and client are right: alone, behind a proxy on the same host, and behind one elsewhere; a certificate from a test authority survives a restart, and two supplied files work; two signed-in people behind one address have separate limits; blank settings are unset; the example key is refused off `localhost`; port 465 mail works; health checks pass with an outbound proxy set; a known topic appears in no log |
| 2 | **Answers are kept** | 20–22, 47, 49, 61, 65, 66, 75, 77 | answers the server lost return after any kind of restore; order holds with a clock years ahead or behind, on two devices; an answer the server cannot read blocks no other; one person's answers never enter another's account; no question or problem inherits an old one's credit |
| 3 | **Node identity** | 46, 63 | a node renamed and moved keeps its address, evidence, tracks, requests and open draft; a dropped id, a reused name and a stray file are refused at the pull request |
| 4 | **Content packages** | 13–19, 39, 51–53, 62 | an install with no GitHub App takes the newest package it can read, keeps the last when it cannot, and rebuilds with the network off; a tag by the App is refused; an unchanged folder writes nothing; no page offers what cannot land |
| | ***The first landing (#324), and the first published content*** | | |
| 5 | **Accounts an operator runs** | 9, 26, 29, 32, 37, 40, 54, 55, 68, 71 | with no SMTP, an added person sets a password and signs in; a forgotten one is reset the same way; closed sign-up refuses email and GitHub; the next holder of an address gets nothing of the old account; deleting an account also deletes its assistant chats; every change of role or access shows who made it |
| 6 | **Releases** | 1, 11, 12, 25, 43, 44, 48, 70 | a release started by hand from a green `main` publishes images with their notices, pulled by a machine that is not signed in; a changed released migration is refused; a browser that used the old release opens the new one, in an open tab and on a fresh visit |
| 7 | **Install** | 2, 8, 10, 42, 69, 72, 73 | on a clean, stated Linux with Docker, an added learner finishes a node; a second or interrupted run changes no secret; an install without content fails instead of opening; it survives a reboot; an operator sees one notice for a failed backup, refused content or a new release; the privacy page and data sheet are written |
| 8 | **Backup and restore** | 24, 38, 56, 58 | an encrypted copy leaves the disk hourly and is read back; a missing destination and a damaged copy show as failures; a restored copy stays closed and sends nothing out until an operator confirms its people |
| 9 | **Upgrade** | 60 | CI upgrades a full copy of the previous release's data and fails it at settings, migration, content, a full disk and a killed script; each time the old site is whole; going back after reopening passes part 8's test |

**Why this order.** 1 and 2 repair today's app and are worth doing whatever we ship. 3 comes before any node lands, since everything stored
names a node. **Our own site is the first install**, made by part 7 like anyone's. Its upgrades, and those of one throwaway install without the GitHub
App, prove 9 before a lab relies on it. Until then releases are marked as pre-releases.

## How each problem is solved, once

**A server has one address, but the code asks for it in five places.** One setting holds it, and the host, origin, scheme and cookies are worked out
from it, never from a header. The nginx we already ship gets the certificate itself, or uses two files from the institution. Behind the lab's own proxy, one number
says how many proxies stand in front, and allauth's function finds the visitor, for our limits as for its own. A signed-in person is counted by account.
Access logs hold no query string. Redis has a password. *Untried: a certificate from the real authority.*

**A browser and the server can disagree about which answers are kept.** Three rules:
- **Compare, don't remember.** Both work out one fingerprint of the ids they hold. If they differ, the browser sends and fetches again. This works after any restore, by any tool.
- **An answer is never dated before the log it joins.** Order then holds whatever the clock says, and the server never changes a date.
- **The server keeps what it cannot read**, since it derives nothing from answers.

Every send names its account, and the server refuses another's. *Sign out* deletes answers once the fingerprints match; a session that merely ended hides them.
Question ids are random. A tab that sees a newer version offers a reload, never during a self-test or an unsaved edit.

**A node's folder name is its identity, so a rename loses everything.**
- **The id is the first name the node ever had.** It never changes, and is what links and everything stored use, as they do today.
- **The history** is one file beside `regions.yaml`, listing only what was renamed or removed: `k-mers: [kmer-basics]`, `old-topic: removed`.
- **The digest** is worked out from the files inside the folder. A draft remembers it, so a rename does not drop the draft.
- One check on every pull request: each id is still there or marked removed, lists only grow, and a name belongs to one node.

**Authors need the latest content and learners the published.** A site shows one or the other. With the GitHub App it follows `main` and is where the team
writes. Every other site follows published packages. Nothing ever asks which of two versions it is looking at.

**A package is one file on a GitHub release that nobody can change afterwards.** An install fetches the latest daily and runs our validator on it: if it
passes, it is used and kept in Postgres; if not, the install keeps what it has and says so. Each app release carries a copy for a first start.
Versions only go forward. Only a named person can create a version tag, and only from `main`.

**Without mail, nobody can join or reset a password.** An operator **adds a person**: the account exists at once, and the only link is *set your password*, which
is allauth's own reset link. It works once, for three days, and dies if the account or the operator who made it changes role or is deactivated. The secret is after the `#`, so no
log holds it. Mailed resets use the same page. `createsuperuser` makes the first operator and `changepassword` rescues one. Invites, and their table, mail and join
page, are deleted.

**An upgrade and a restore are the same act.** Our containers fill a **new database** beside the live one, from the live one or from a backup, then migrate it
and check its content. One small file then names it as live. Until that moment, any failure leaves the old site as it was. It refuses to begin
while the old app is still connected, or without room for both. The old database is deleted soon after reopening; going back later is a restore. *Untried.*

**A restore brings back an older list of people.** It gets a new secret key, which ends every session and link. It starts closed, with mail, GitHub, models and backups
off, until an operator has checked the list of people and says this machine is the real one. A rehearsal is a restore nobody confirms.

**A backup is a key to the whole install.** restic, an existing tool, encrypts it, copies it away, reads it back and deletes old ones. Sessions are left out.
The recovery key must be kept somewhere other than the server.

**An install is a Compose file, not a second program.** The release's file names each image by its fingerprint, which Docker checks. A container writes missing secrets into a volume, so they
stay with the database they open. A short script saves typing for install, upgrade, backup and restore, and an IT team can do without it.

## What we do not promise

- **Going back after the site has reopened loses what was done since**, except answers still in browsers.
- **After a restore, up to an hour of account changes is undone.** A changed password is the old one again, and people added since are added again, without their answers.
- **Answers are lost** if they are newer than the backup and their browser has signed out, or if an install changes address before they are sent.
- **An operator is trusted.** They could enter a learner's account by a password link. The account shows who made the last one.
- **Whoever takes over our GitHub account could publish to every install.** Two-factor sign-in is the guard until our own signature arrives, before the first outside lab.
- **People signed out on one browser share one record** (36), until the schools part.
- **A lab gets our nodes, not our named tracks**, cannot write its own, and its topic requests do not reach us.
- Only the latest release is supported, on 64-bit Intel and AMD, with our own Postgres.

## Later, each approved again when it comes

| Part | What waits with it |
|---|---|
| **Offline and schools** | 23, 36, certificates without the internet, pupils under 13 (34), installing from files |
| **Institution sign-in** | 27, 28, 30, 31, 33, 45, limiting sign-in to an institution's domains |
| **Identity** | 35: name and logo |

Also later: one site for both authors and learners, ARM machines, tracks in packages, an institution's own nodes, SAML, LTI (launch only).
**Not planned**: many institutions on one server.

## What this changes in older decisions

- **R1, R3 and `CLAUDE.md`** have the app follow `main`; now only an authoring site does. Settles part of R8's question 4. Hosting itself was left for later.
- **M8.1** has sign-up always open, invites, and Studio never showing a learner's account. Part 5 changes all three.
- **M8.2** refuses a date over a day ahead and an entry it cannot read. Part 2 keeps both.
- **M4F.4** has a landed node reach learners in seconds; now it waits for publishing.
- M1's rejection of an opaque id **stands**.

## Decided on the open questions (operator, 2026-12-30)

- **The site we write on and our public learners' site are separate installs.** The demo is the learners' one.
- **A Compose file and a short script**, instead of a launcher like Labs'.
- **Anyone who finds a lab's address can read it.** The content is public; strangers can also use the lab's model allowance, up to the daily cap.
- **Operators see that a learner's account exists**: name, address and state, never evidence or last sign-in.

Withdrawn: recording a node's version on each answer. Nothing would read it, and it changes with every typing mistake fixed.

## What keeps it maintainable

The operator's rule: **simple is good, but never at the cost of the long term.** Two designs were too thin by it, and change:
- **Our own signature comes before the first outside lab**, not with Offline. Our own two sites can start without it.
- **An id means nothing to the app.** Pages and search use a node's current name and title, and an address works by any name it has had. A better kind of id could then be given to new nodes later, with nothing stored to convert.

The rest hold, on these conditions:

- **The script only calls Compose and our containers.** Every decision is made inside a container, in tested Python; a script that starts to decide is a launcher again.
- **The fingerprint has one shared set of test cases**, read by the server's tests and the browser's.
- **The password link uses allauth's own setting for its token**, with a test that fails if an allauth upgrade changes it.
- **The upgrade-and-restore step is tried in a throwaway before its spec is written.** If it fails, its part is designed again.
- **Look again when it stops fitting:** the operator's check of people, once an install has hundreds.
- **Learners' requests:** the learners' site can link to the writing site's request page, so nothing has to pass between the two.

## Defects today, whatever is decided

Gaps 5, 7, 15, 19, 22, 37, 47, 48, 54, 55, 62, 65–68, 75 and 77 were wrong in the code when this was written.
Those that reached people's data were fixed first (#622), and eleven more are #611 to #621 (#623); the rest belong to their parts.

## What is next

Part 1 (#625): its spec is approved, its plan comes next. Parts are built one at a time, each spec reviewed before its plan.
