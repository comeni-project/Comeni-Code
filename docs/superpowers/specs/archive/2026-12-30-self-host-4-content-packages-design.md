# Self-hosting, part 4: content packages

Part 4 of nine (#628, under #624). It closes gaps 13, 14, 16–18, 39, 52 and 53 in [the research](../../../notes/research/2026-12-30-self-hosting.md); 15, 19, 51 and 62 were closed earlier (#597, #613, #614, part 3). **Approved by the operator, 2026-12-30.**

## Why

Today a site gets content in one way that works: through our GitHub App, from the latest `main`. A lab has no App, and should not get a node the minute it merges. It also keeps no copy of the files, so it can rebuild nothing without the network. And its Studio would let people write drafts that can never land.

## Done when

- An install with no GitHub App takes the newest package if it can read it, and keeps the one it has when it cannot.
- It rebuilds its index with the network off.
- Only the people named can publish a version. Studio's App cannot, by any road.
- On such an install, no page and no route offers what cannot land.
- A package is published by the real workflow and read by an install, in a public throwaway repository.

**Non-goals:** the copy inside each app release (part 6, which this part gives the means); telling an operator that content was refused (part 7); our own signature (#634); tracks in packages; an institution's own nodes; more than one source of content.

## Decisions

### Publishing

**P1. A package is one file on a GitHub release: `comeni-code-content.tar.gz`.** It holds the registries (`names.yaml` with them), every node's folder, `LICENSE`, and `package.yaml`:

```yaml
version: 13
commit: "b6956619aab578817ef68335830af9f117f8ae84"   # of comeni-code-content
```

It holds nothing else: no `.github/`, no README. Order, times and owners inside are fixed, so the same content and version give the same bytes with the same tools. `code-schema package` writes it and `code_schema` reads it: one writer and one reader, with no web or Django in either.

**P2. A version is a whole number**, tagged `v13`. Content has no compatible and incompatible changes to tell apart, as code does, and one number cannot be compared wrongly. The release carries its date.

**P3. Packages are published from a repository of their own**, `comeni-project/comeni-code-packages`: public, holding one workflow, a README and the releases. The people named are those who may write to it. **Studio's App is not installed there**, and nothing else is.

This is new since the parts list, which protected a tag in `comeni-code-content` instead. That does not hold: the App must be able to write there, and whoever can write can also make a release. It could publish a false *version 999* under another tag, and every install would take it.

**P4. A person publishes with a button**: *Run workflow*, on the content's `main` or an older commit of it. The workflow then:
1. refuses a commit that is not on the content's `main`, or was published already;
2. runs the pinned validator, and refuses content with a problem or with no nodes;
3. takes the next number, builds the package, makes a *draft* release, attaches the file, and publishes it. Two runs wait for each other.

If it refuses, nothing exists and no number is used. **Immutable releases are on**: once published, neither the file nor its tag can change, and a deleted release's tag cannot be used again ([GitHub's documents](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases)). The workflow itself changes only by a pull request with a green check. A bad package is mended by publishing the next one; nothing is taken back.

### Following

**P5. A site has one source of content, chosen by its settings:**

| Settings | Source | What it is |
|---|---|---|
| the GitHub App | `main` | the site where the team writes |
| `CODE_CONTENT_PACKAGES` | packages | every other site. Its value is the address to ask, or `files`: only those given by hand (P8) |
| `CODE_CONTENT_ROOT` | a folder | development and tests |
| none | none | development; `rebuild_index --root` fills it, as now |

Two of them together are refused at start. The address is `https://github.com/comeni-project/comeni-code-packages/releases/latest/download/comeni-code-content.tar.gz`, which part 7 writes into an install's settings. It is set, not assumed, so a test or a developer's machine never fetches by surprise, and an institution can name its own copy on any web server.

**P6. Packages are a third `Source` of the follower that exists** (`follow(source)`, M4F.1). Every five minutes, as now, it compares what should be live with what is.
- **What should be live is the newest package kept in Postgres** that this code can read. If the newest is refused, the same round goes on to the older one, so an upgrade never leaves the site without content while it waits. No rebuild needs the network.
- **Once a day it asks for a newer one**; after a failure, again in an hour. A failure to ask never stops the rest of the round. A round also runs when the worker starts.
- **It sends back the file's `ETag`**, so *nothing new* costs no download. The `ETag` and its address are kept on the package's own row, and only the newest kept row's is sent. So after a restored database, or a download that was not kept, the site asks as if for the first time.
- **Versions only go forward.** A package not newer than the newest kept is dropped, whatever GitHub calls *latest*.
- **At most two are kept**: the one in use, and a newer one that was refused, since a newer app may read it. A build records its version.

**P7. A package is judged by the validator, as `main` is.** If anything in it refuses, all of it is refused, the site keeps what it shows, and the build records why. The app then says *content 13 cannot be read by this version of Comeni Code* before the problems. A half-downloaded or damaged file, one with a path outside its folder, or one over **200 MB, or 500 MB unpacked**, is not kept at all. The kept packages are in the database, so in its backups too.

An install too old for the newest package misses those between, since only the latest is offered. It keeps working on what it has, and only the latest app is supported.

**P8. `rebuild_index --package <file>`** keeps a package from disk, by the same rules as a downloaded one, and runs a round. It is how part 6's copy is used at a first start, and later how a site without the internet gets content.

### What a site that follows packages shows

**P9. A site that follows packages does not offer writing.** One fact, `authoring`, is false exactly when P5's source is packages. It is sent with `/api/me`.
- **Its Studio has Tracks, AI and Team.** Skeletons, Implementing, Requests, Drafts, Assistant, Review and Land are gone from the rail, and their addresses say *Lessons are written on another site*. `STUDIO_PAGES` marks each page, so there is one list. `/studio` opens the first page a person's role allows, and *Open Studio* shows only if there is one.
- **An author has nothing to do there**, so Team does not offer that role, and its words about writing and landing go. Someone who already has it keeps it, and sees the learner's site.
- **The AI page lists only the models this site can use**: the default, goal suggestions and connecting text. `ai/sites.py` marks each one, and setting another is refused.
- **The API refuses writing too**, with one refusal (CA0118, 404) before it asks who is calling. Every router an app declares says *writing* or *not*; one that says neither fails at start. Routes are refused per request, never left out, so the API's description is the same everywhere.
- **Learners are not offered a topic request**, since nobody here can answer: not in the search, nor in the two places on the route page, and `/request` says so. `/api/requests` counts as writing. A link to the writing site can come when that site has an address.
- **Nothing is deleted.** A site that changes source keeps its drafts and requests, out of sight.

A development stack without the App still shows all of Studio, and *Land* says it is not configured, as today.

**P10. The writing site's index stays the index of `main`.** So a node landed but not yet published can be linked to and corrected there (gap 52), and no page ever asks which of two versions it shows.

## What changes where

| Where | What |
|---|---|
| `code-schema` | `packages.py` (write and read; the one safe way to unpack, with its limits), the `package` command, one diagnostic for a file that is not a package |
| `content` app | a table of kept packages; a build's version |
| `landing` app | `PackageSource`; the GitHub client unpacks by the same function |
| settings | `CODE_CONTENT_PACKAGES`, and the refusal of two sources |
| `api.py`, each app's routes | *writing* or *not*, and the one refusal |
| web | P9: the rail, the gate, `/studio`, Team, AI, the account menu; the start, route and request pages |
| `comeni-code-packages` | made by the operator's yes: the workflow, the README, a ruleset for `main`, immutable releases on |
| `comeni-code-content` | its README says where versions are |

## How it is proved

- **Package tests:** the same bytes twice; read back equal to the folder; each kind of bad file refused.
- **Following, against a local web server:** first package; nothing new; a newer one; an older one offered; one refused, then read by newer code; the newest and the format both changed by an upgrade; damaged, then whole at the same address; too large; the server down; an older database restored; then the network off and the index emptied.
- **P9:** every route, one by one, on a site of each kind; the pages in a browser.
- **The whole way, once,** in a public throwaway repository with the same workflow and settings, deleted afterwards: publish the Salmon nodes twice, install both, try to change one, publish the same commit again. Then that the App's own list of repositories does not hold the new one.

**Tried already,** on another project's public release: the *latest* address works with no account, sends none of the API's hourly-limit headers, answers *not changed* with no bytes when given its `ETag`, and 404 when a release has no such file.

## Rejected

- **Following `main` without the App.** Anonymous API calls are limited to 60 an hour an address (gap 13), and learners would get unpublished work.
- **Content only inside app releases.** Every corrected sentence would need an upgrade.
- **Our own server or a registry.** One more thing to run and secure, for what a release gives.
- **GitHub's automatic source archive of a tag.** It cannot be attached or checked as a file, holds what is not content, and its bytes are not promised to stay the same.
- **A second file saying what is newest.** The two could disagree for a moment; the `ETag` answers the same question.
- **A number in the package for the app it needs** (gap 14). Someone would have to remember to raise it. The validator already knows, and cannot be forgotten.
- **Publishing from `comeni-code-content`, with its tags protected** (the parts list). See P3. Protecting every tag, and checking the tag against the package, still leaves the App able to replace a draft's file before it is published.
- **Publishing by pushing a tag.** A refused one would leave a tag with no release, for anyone who can write to use.
- **Hiding Studio wholly on a learners' site.** Tracks, models and people are that site's own.

## Risks

- **Whoever takes over the GitHub account of someone who may write to `comeni-code-packages` can publish to every install.** Accepted until our own signature (#634), which comes before the first outside lab.
- **Installing the App on every repository of the organization** would undo P3. The README says so, and it is checked at the first landing (#324), when the App's key is made again.
- **The packages repository pins the validator separately** from the content's. If its pin is behind, publishing refuses newer content, which says what to do; it never publishes wrongly.
- **A new app stricter than the published content could refuse it.** The upgrade checks content before it switches (part 9), and a release tests the newest package (part 6).
- **GitHub sees the address of each install that asks**, and we see how many downloads there were. Nothing about its people is sent.

## What this changes in older decisions

R1 and R3 have every app follow `main`; now only the writing site does. M4F.4's *a landed node reaches learners in seconds* becomes *when it is published*. M4F.2's sources are three. The parts list's *only a named person can create a version tag* becomes *can publish*.
