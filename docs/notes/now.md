# Now: what is true, and what is next

The consolidated state of the project. **Read this first**; then any entry still in
[the journal](journal/). [How this page is kept](compaction.md); each line cites its entry, whose long
form is in [the archive](journal/archive/).

**Compacted through: 2026-12-19** (M8 accepted).

## Where the work is

- **Done**: M0–M3 (#79); M4 but its landing (#74); M5 (#445); M6 (#325); M7 (#481); **M8, the learner
  loop (#523)**, walked end to end. Step backs (#527) and review (#528) are skipped for v1. (to 12-19)
- **Now: the refactor** to one source per fact (parts in the journal, 12-20) → the operator's walkthrough →
  M4.9d's real landing (#324) → M9, the Salmon demo. DNA is the first content candidate. (operator, 12-20)

## How work is done now

- `CLAUDE.md` holds the loop. Besides it: a part's deferred minors go in one `deferred` issue, a
  fresh reviewer reads each branch, **merges wait for the operator's yes**, and a new screen is a
  board on the canvas before it is built. A quality pass between parts, when asked. (09-17 to 10-07)
- **The app before the pages**: content and polish wait for the MVP's end; screens still match their
  boards. **Only what the operator wrote or checked goes to `comeni-code-content`**: nothing
  seeded from fixtures or a model; Salmon is not the first route. (2026-09-29, 10-16)

## The content format (`code-schema`)

- A node is a folder: `node.yaml` (fields, links, resources, try questions), a MyST `body.md`
  and an optional `exam.yaml`; the writer round-trips all three byte for byte. (09-18 to 10-05)
- **The body is blocks** between top-level fences: text, `:::{try} <id>`, callouts, `sequence`,
  `math` (TeX), `example <title>` (Markdown, never run), `image <file>` and `figure <stem>`;
  and one `problem`; a body that would not write back is CS0415. (09-29 to 11-07)
- **Images** (CS09xx): byte-sniffed PNG/JPEG/WebP ≤ 2 MB; `node.yaml` records alt, author, licence
  (CC0, PD, CC BY, CC BY-SA), optional source. File, record and block save together (#360). (10-21)
- **Figures** (CS10xx): `figures/<stem>.yaml` holds component, alt, data, optional source/interact.
  Pure `code-figures`: table, chart (allowlisted Vega-Lite, ≤ 3 series), flow, sequence-track,
  five de Bruijn kits computed from reads (`derived`; an edge is one read's step, #408).
  Ambiguous YAML, duplicate keys, controls/tags: CS1023 (`readings.json`). Files stay as written;
  files follow their last placement. `interact: {task: trace|pick}` makes one a question's. (to 11-06)
- **Problems** (CS11xx): `problem.yaml` names a **kit** of the pure `code-problems` (a Strategy:
  generate, solve, check, its mistakes; splitmix64), params and a sample from a seed (≤ 2,000 B); a
  20-seed self-test at validation; each problem names its `field`. Kits are Python (#425). (11-07 to 11-13)
- **Formulas** (`code_schema.math`): `$…$` in text, callouts, examples and stems, found as
  remark-math finds them (`tests/fixtures/math-cases.json`, run by pytest and vitest); refused when
  unbalanced, linking, colouring or defining macros (CS0419–CS0425). (2026-10-16)
- **Every problem has a declared code** in `diagnostics.yml`, never renumbered. (09-29)
- **Three link kinds, each with a reason**: *needs*, *goes deeper*, *related* (both ways, at most
  four); *helps* and *any-of* refused until needed. **A need is what understanding the claim
  requires**, never a tool: *de Bruijn graphs* sits below *Salmon*, not on its route. (09-18, 09-19)
- **Registries are content**: `regions.yaml`, `providers.yaml`; a video names `youtube:<id>`. (09-21)
- **A question composes an answer** (choice, number, sequence, order, figure) in a `TryQuestion`
  (ask, hints, optional `figure:`) or an `ExamQuestion` (title, claim, a stem of blocks). A figure
  answer is a try's figure or a stem's one figure (CS0338, CS0824), right when the k-mers picked are
  one of `accept`, filled at read (`compare=False`). An option is text or a figure. (09-20 to 11-06)
- **An exam pool** (`code_schema.exam`, CS08xx): at most 40, ids apart from try questions; under 4
  is a *warning*. **Exam answers are not a secret in v1** (M4E.6). (10-05)
- Warnings never refuse; one block codec (`block_json`); edits are pure (`code_schema.edits`). (10-05, 10-09)
- `tests/fixtures/salmon/`: 26 real nodes, a 17-stop route to *Salmon*; ten hold pools. (to 12-18)
- **Variants** (CS0826–31): `variants: {kit, params}` in place of an answer; a question kit of `code-problems`
  draws the values and works out the answer, and the stem must say them; 20 seeds checked. (12-19)

## The index and the API (`apps/api`)

- **The index is rebuilt all or nothing**, one `IndexBuild` row per attempt (its commit, its source's
  kind); outside it a node is named by id, never a foreign key. (2026-09-19, 2026-10-06)
- `GET /api/nodes/{id}` (neighbours, resources, questions, the body as `blocks`), `/api/routes` (with
  `missing_goals`, `total`), `/api/search`, `/api/topics`, `/api/explore`, `/api/health`; 404 for a miss,
  503 before any build; error bodies carry a `code`. (09-19 to 11-16)
- **`code_api/content/reads.py` holds every read, `code_api/content/schemas.py` every schema.** Exam pools
  are their own table, sent drawn from a seed, answers included: `/api/nodes/{id}/exam?seed=`, and
  `/api/exam` for up to 15 topics. (12-18, 12-19)
- **Index numbers are text** (jsonb drops exponents); `content.snapshot` reads rows back. Images
  and figures (`NodeFigure`: data, derived, interact) are served; a learner gets only the figures its
  page draws (#411); Studio alone sends a file's text; Review holds a key until answered (#414).
  **Each request loads the whole index**: fine at 26 nodes; later cached per digest. (09-20 to 10-21)
- **The learner's problem** (`code_api/content/problems.py`): `NodeOut.problem` with a `version`; `…/problem/
  dataset` and `…/problem/answer` run the kit, keep nothing, never send the answer (CA0009–12). (11-09)

## Accounts (`code_api.accounts`)

- **django-allauth, headless** (`/_allauth/`, providers a table; GitHub off until set); `/api/me`
  hands out the CSRF cookie (#234). A user: email, a `public_id` UUID, and no role (a learner) or
  one, author < reviewer < operator; the integer key never leaves the database. (10-05 to 12-03)
- **Sign-up is open, 13+ confirmed**, by a six-digit mailed code or GitHub (its verified address
  only). **An invite grants a role** to its address (hashed, single-use, seven days);
  `invite_operator` makes the first. Unverified accounts go after seven days. (10-05, 12-03)
- **`studio(min_role)`** gates Studio: 401 `CA0101` (before CSRF), 403 `CA0102`; learning needs no
  account; the last active operator stays one. (2026-10-05)
- **`/api/account`**: rename, export, delete; deleting anonymises the row, after a real recent
  sign-in by any method (CA0113). The client address is the last proxy's word. (12-03)

## Learner evidence (`code_api.learning`, `apps/web/src/learner/`)

- **An append-only log, written in the browser first** (IndexedDB, else memory) and synced to the account:
  batches of 100, idempotent by entry id, adopted at sign-in; `/api/me`'s `evidence_seq` says when to fetch.
  Kinds: answer, shown, known, forgotten; unsure (v2), tested (v3), route (v4). (to 12-19)
- **Only the browser derives `known`** (`known.ts`); the server stores and validates. Known means
  every check answered right, or *I've got this* on a node with none (CS0340 advises the author);
  it ends with *I've forgotten this* or a failed self-test. Links carry only the URL's `known`. (12-15)
- A page reads only the entries of whoever is signed in; a failed `/api/me` reads the signed-out log and
  syncs nothing, and a later failure signs nobody out. Studio never imports `learning`. (12-15, 12-19)
- **Placement**: best of three a topic, from the level the learner names, which marks nothing
  known. **Self-tests**: solid, shaky or not yet per topic, never a score; *not yet* forgets
  the topic, which comes back alone (#549). The place in a test is in `localStorage`. (12-18, 12-19)

## Drafts (`code_api.studio`)

- **A draft is a working copy of one node**, opened from the index or new; one live draft (open,
  submitted, approved) per node. **A save is one edit, one `Revision`**, or none: stale is 409
  CA0203; the files must re-read as exactly the edit (CA0208, CA0210). (2026-10-05, 10-06)
- **Verify** runs the graph rules with every live draft that reads in place over the index; a link
  to a draft of a new node is CA0224, a warning. A draft is shown the problems in its folder and
  those gone without it (two graph runs, compared without wording, #340). **The checklist** wants it
  clean, a level, a resource and four exam questions, with each question's checks. (10-05 to 10-16)
- **Review** (`review.py`): submitting needs the checklist and the latest revision and freezes the draft
  (409 CA0211). A reviewer gives a **verdict per key** (`keys.py`: the node, each block, try, resource and
  exam question; `Verdict` rows), approves the draft once every key is approved and every question answered,
  or **sends it back** with requests per block or a reason; reject is gone. Each transition takes the row
  lock; `DraftEvent`, the append-only log, replays to `Draft.state`. (2026-10-06, 10-14)

## Landing (`code_api/studio/landing.py`)

- **An operator lands approved drafts as one commit and one pull request**, opened by the GitHub App
  through the Git Data API with **no checkout anywhere**: checked in place against the index, landed
  by any worker, polled by beat, auto-merge on. Provenance: `@login` or a display name, never an
  email. Off unless `CODE_GITHUB_APP_*` are set. (2026-10-06 to 10-21)
- **A draft is in one live landing**; a stale one is dropped (CA0306–CA0308); a failed landing
  holds its drafts until closed; a claim token parts recovery and a slow worker. (10-06)
- **A batch carries every draft its links need**, else CA0312; Ready rows name what they `needs`.
  **The App is `comeni-code-studio`**; the content repository holds its login (*studio-app*). (10-16)

## Following `main` (`code_api/studio/follow.py`)

- **One reconciler, `follow(source)`**: if `main`'s head differs from the live build, build from its
  tarball; merged landings in the live build mark their drafts **`landed`**. One try-lock. Sources:
  `GitHubSource`, `FolderSource`; beat, the landing poller and `rebuild_index` all call it. (10-06)
- **`main` wins**: a stray folder build is put back next round; a refused head falls back to
  `main`'s last good build; the command exits 2 (CA0007) when its source cannot be read. (10-06)

## AI (`code_api.ai`, M5.1)

- **One in-process LiteLLM door**, pinned 1.105.1; only this app imports it. Declared sites,
  per-site models/caps/settings, encrypted connection keys, operator Models/Usage page. (11-15)
- `.env` locks the default. Keyless hosted calls refuse; other non-plan calls send `none` so
  LiteLLM cannot borrow a host key. Learner records discard identity; no prompt/reply logs. (11-15)
- **ChatGPT tokens belong to Code**: shared folder, atomic writes, Redis locks. Live sign-in is
  unverified and not a gate (#461 deferred). Tests prohibit model calls. (11-15)
- **Drafting (M5.2)**: Redraft, Suggest a resource and figure Ask run as jobs and make proposals;
  nothing changes a draft before the author's Keep; human edits replay, overlap is a conflict.
  The public provenance file survives landing and rebuilds; excerpts and authors stay in Studio. (11-16)
- **Block scores (M5.3)**: a fresh judge call on a versioned rubric, one bounded redraft below a
  threshold; scores bound to revision and digest, Studio only; a scored key needs the reviewer's
  agree/disagree before approval. (11-16)
- **Goal suggestions (M5.4)**: `POST /api/goals/suggest` picks ≤ 3 ids from search and *related*
  peers; any failure is plain search; ≤ 240 characters, anonymous. **The assistant (M5.5)**: private,
  one open draft a session; its actions are M5.2 proposals; it cannot save, submit or approve. (11-16)

## Requests, tracks and skeletons (M7, `code_api.studio`)

- **Requests**: learners submit an unresolved search (opaque idempotent receipt, hourly bound); a
  person accepts, merges (into a node or a live request, its demand moving), declines or snoozes,
  version checked and logged. **Grouping only suggests.** Asking again after a decline is a new
  request that links the old one (#505). (11-16, 12-03)
- **Implementing (S8)**: assign an author and a reviewer, start a normal draft; stages follow the
  draft, and approved is never live; ranked by route attempts blocked, then demand. (11-16)
- **Connecting text**: one bundle per goals, with no learner state (#506, #507), labelled unreviewed,
  hidden on a graph change; a failure is retried after 15 minutes. **Tracks (S9)**: a reviewer
  passes each text but their own; stale tracks leave the catalogue. GETs never write. (to 12-03)
- **Skeletons (S18)**: a pasted outline with source, version and licence; ≤ 20 stubs, ≤ 4 needs
  each; a judge scores 1–5, one redraft, ≤ 4 calls; a person maps stubs and sends them to Requests. (11-16)

## The weaver and search (`code-weaver`, pure)

- `weave` walks *needs* back from the goals, by region then first-reached, byte-identical; levels never
  change a route; known topics end it and `forgotten` ones come back; `explore/rules.ts` repeats the walk,
  so change both. `find` ranks topics with no model. (09-19, 09-20)

## The web app (`apps/web`)

- React Router: `/` leads to the route last opened, else `/start` (L1); `/route` is Home (L3, L4): tabs, up
  next, Map | List; `/node/:id` (L5), `/placement`, `/test`, `/knowledge` (L9, a list by subject),
  `/explore` (L12, tracks over topics; rows and facets at ~12 tracks), accounts, `/studio/*`. Page state
  lives in the URL. (09-21, 10-07)
- **Accounts**: sign-up, `/account`, Join's three states; `safeNext` keeps returns on the site.
  **Studio has one gate**: `STUDIO_PAGES` lists each page and its role. (10-07 to 12-03)
- **The workbench (S3)**: `edits.ts` commands sent by `useDraftEdit` (one GET, one write a save); editors
  save when left; a click during a save waits (#255); Checks asked only while shown. (10-09 to 10-16)
- **Review (S6)**: the queue, a colourless word diff, a verdict per key, bulk approval. **Land
  (S10)**: Ready, the landings (a moving one asked every 15 s), Close, main and the index. (10-14 to 10-16)
- **Problems**: `node/Problem.tsx` (a seed per browser); the Problem tab (S5), a form over
  `problem.yaml` (`yaml/document.ts`) with an explicit Save. (11-09 to 11-13)
- **Formulas**: KaTeX 0.19.0 strict in a `try`, bounded; unreadable shows as source. **The exam builder**:
  `ExamEditor`, `ExamSidePanel` (as `TestQuestion` asks it); `AnswerEditor` for both. (10-13, 10-16)
- **Figures** (`apps/web/src/figures/`): one *Figure N* sequence; server checks twinned (`kits.ts`,
  `read.ts`) on `cases.json`; Vega lazily, interpreter, SVG (#371). `FigureAnswer`: k-mer buttons, picks
  along arrows, nothing given away. **The composer (S4)**: Choose, Data, Interaction, Describe; a `yaml`
  Document edited by ops, untouched lines kept (#385). (10-16 to 11-06)
- **One of each**: `sendJson` writes (`sendForm` uploads), `useMe`, `api/queries.ts` (every key and hook),
  `url.ts`, `ErrorNotice`; `test-kit.tsx` fakes fetch. (09-21 to 10-16)

## The stack, CI and guardrails

- The Compose stack runs on 127.0.0.1:8090; `ops/stack-check.sh` checks it. A Content Security
  Policy on the app's pages, not `/api/`; no `form-action` (GitHub sign-in). (2026-09-21, 10-21)
- CI runs `python`, `web` and `stack`. In `comeni-code-content`, `review` passes Studio's app and
  `MAINTAINERS`; anyone else needs a maintainer (#102). Test names stop at 300 characters. (to 11-13)

## Decided, and not to reopen

- **Khan Academy is linked, never embedded** (#76); skeletons come from open outlines. (09-17, 09-29)
- **Five content levels** describe nodes, never learners; accounts 13+ until a consent spec; First
  steps is in the MVP. **Self-tests** from exam pools are v1's mastery system, per node. (09-17)
- **An invariant written before the building may change when it is stale** and the product is better
  without it (operator); invariant 8 was, and 9 stands. (12-03)

## Open

- **First landing (#324)** follows M8 and the walkthrough; the operator narrows the app to
  `comeni-code-content`. The App's key is lost: find or reissue it. (11-16 to 12-03)
- **Before production**: `CODE_SMTP_*`, and a GitHub OAuth client for learners. **The canvas** lacks M8's
  boards: which account holds it is not known. *What you know* was planned as connected maps (L9). Walk S7's
  *asked before* line, route bridges, the Account page, signed-in Join, GitHub sign-up and CS0340 in Checks.
  (12-03, 12-15)
- **Unplaced**: citations (W5.1's `cite`, S3's Sources), the Graph screen (S2), a rate limit on the
  problem routes before the site is public, pruning `IndexBuild` rows, R8's questions. (to 11-13)
- **Deferred**: #131, #134, #176, #188, #189, #203, #204, #216, #217, #234, #235, PR #139's minors;
  **#260 … #407, #421, #426, #433, #442, #539 at the end of the MVP's first loop**. (to 12-19)

## Known traps

- **Trust a check's exit code**, not a pipe's; use CI's env. Link checks read tracked files only.
- **Compose rebuilds nothing by itself**: `rebuild_index` after a fixture change (and migrations 0007,
  0009), `--build` after code, reload the browser. Restart Postgres/Redis after reboot. (09-21 to 11-13)
- **An app declares every workspace package it imports**. **Stop a server by its PID**, never
  `pkill -f`. Concurrent pytest runs collide. Check ports with `ss -ltnp`. (09-17 to 11-13)
- **`comeni-code-content` holds no nodes yet**; its `code-schema` is pinned at `38d09dc`. (09-18, 10-05)
- **A walk that must not reach GitHub**: `runserver` with an `.env` leaving the app out, Compose's
  worker and beat stopped; tests turn the app off unless one sets it (#337). (10-16)
- **Browser walks**: CDP on port 0 with `DevToolsActivePort`; `force_login` (container
  `SERVER_NAME="localhost"`); Enter is `text: "\r"`; use multi-node drafts (CA0202); screenshot
  headless (Dark Reader). Stubbed web tests miss schema errors. (10-16 to 11-13)
- zsh: an unquoted `$var` never splits. `Closes #1, #2` closes only #1. CI may need a PR reopen;
  nginx forwards `Host $http_host` for CSRF. GitHub compares ≤ 300 files. (10-05, 10-06)
- Celery acknowledges delivery; `on_commit` needs `robust=True`; importlib mode omits test folders;
  tarfile `data` drops a leading `/`. Rebuild breaks `vite preview`. (10-06, 10-07)
- **A query that failed is pending again as each reader mounts**: never unmount on pending. A page test
  needs `EvidenceSync` beside the page to sync. A `fieldset` needs `min-w-0`. (12-19)
- **`useBlocker` needs the data router** (page tests use `renderAt`); `userEvent.type` reads `[`, `{`
  as keys: double them. React Router moves in a transition. (10-07 to 11-06)
- Pin `accounts` in migration tests. Tailwind 4: third-party CSS in `layer(base)`; Ninja fixed routes precede
  `{param}` routes. Ninja silently replaces a schema of the same name in the OpenAPI document. (10-05 to 12-15)
