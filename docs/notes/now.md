# Now: what is true, and what is next

The consolidated state of the project. **Read this first**; then any entry still in
[the journal](journal/). [How this page is kept](compaction.md); each line cites its entry, whose long
form is in [the archive](journal/archive/).

**Compacted through: 2026-12-31** (settings part 2); its parts list stays in the journal, being the plan.

## Where the work is

- **Done**: M0–M3 (#79); M4 but its landing (#74); M5 (#445); M6 (#325); M7 (#481); **M8, the learner
  loop (#523)**, walked end to end. Step backs (#527) and review (#528) are skipped for v1. (to 12-19)
- **The refactor (#577–#590) and the second audit (#598) are merged.** **M9 is dropped.** (12-20 to 12-29)
- **The big plan is self-hosting, one institution, one install: the issue tree #624**, nine parts to a first release
  for one online lab. The nine parts are built. **Next is settings in the app (#667)**: GitHub (#668), mail, sign-up and GitHub sign-in (#669) are in; then where lessons come from (#670). Then the operator tries it all on localhost, with the first landing (#324), before release 1; our own signature (#634) is after. (12-31)

## How work is done now

- `CLAUDE.md` holds the loop. Besides it: a part's deferred minors go in one issue, a fresh reviewer
  reads each branch (rounds of them on a spec, until one finds nothing big), **merges wait for the
  operator's yes**, and a new screen is a board before it is built. (09-17 to 12-26)
- **The app before the pages**: content and polish wait for the MVP's end; screens still match their
  boards. **Only what the operator wrote or checked goes to `comeni-code-content`**: nothing
  seeded from fixtures or a model; Salmon is not the first route. (2026-09-29, 10-16)

## The content format (`code-schema`)

- A node is a folder: `node.yaml`, a MyST `body.md`, an optional `exam.yaml`; the writer round-trips all three byte for
  byte. **Its id is the folder's first name, for good**; names.yaml lists later names and removed ids, and
  `validate --since` holds it to that. Its digest is its version; a file no node reads is CS0707. (09-18 to 12-30)
- **The body is blocks** between top-level fences: text, `:::{try} <id>`, callouts, `sequence`,
  `math` (TeX), `example <title>` (Markdown, never run), `image <file>` and `figure <stem>`;
  and one `problem`; a body that would not write back is CS0415. (09-29 to 11-07)
- **Images** (CS09xx): PNG/JPEG/WebP ≤ 2 MB, with alt, author and an open licence; saved as one (#360). (10-21)
- **Figures** (CS10xx): `figures/<stem>.yaml` (component, alt, data, optional source/interact); pure
  `code-figures`: table, chart (allowlisted Vega-Lite), flow, sequence-track, five de Bruijn kits computed
  from reads (`derived`, #408). Ambiguous YAML is CS1023; `interact: {task: trace|pick}` asks. (to 11-06)
- **Problems** (CS11xx): `problem.yaml` names a **kit** of the pure `code-problems` (generate, solve, check,
  its mistakes; splitmix64), params and a sample from a seed (≤ 2,000 B); a 20-seed self-test at validation.
  **A kit is one Python class** (`Kit`, `FigureKit`), registered as defined; Studio's words for each figure
  kit are one record, `STUDIO_KITS`, and the browser checks and derives nothing. (11-07 to 12-22)
- **Formulas** (`code_schema.math`): `$…$` in text, callouts, examples and stems, found as
  remark-math finds them (`tests/fixtures/math-cases.json`, run by pytest and vitest); refused when
  unbalanced, linking, colouring or defining macros (CS0419–CS0425). (2026-10-16)
- **Three link kinds, each with a reason**: *needs*, *goes deeper*, *related* (both ways, at most
  four); *helps* and *any-of* refused until needed; registries (`regions.yaml`, `providers.yaml`) are content. **A need is what understanding the claim
  requires**, never a tool: *de Bruijn graphs* sits below *Salmon*, not on its route. (09-18, 09-19)
- **A question composes an answer** (choice, number, sequence, order, figure) in a `TryQuestion` (ask, hints,
  optional `figure:`) or an `ExamQuestion` (title, claim, a stem of blocks). **An answer kind is its class**, and
  nothing else asks its kind (a guard); a figure answer is a try's or a stem's one figure (CS0338, CS0824). (to 12-28)
- **code-schema's modules import downward** through one list of layers (`tests/guards/test_schema_layers.py`; #596).
  **A record writes itself** beside its reader; a node's own fields are `NodeFields`; an item's key is an `ItemRef`;
  a new question's id is random, never reused. (12-28 to 12-30)
- **An exam pool** (`code_schema.exam`, CS08xx): at most 40, ids apart from try questions; under 4
  is a *warning*. **Exam answers are not a secret in v1** (M4E.6). (10-05)
- Warnings never refuse; codes in `diagnostics.yml` are never renumbered. Salmon's route has 17 stops. (09-29 to 12-18)
- **Variants** (CS0826–31): `variants: {kit, params}` for an answer; a question kit draws and solves it. (12-19)

## The index and the API (`apps/api`)

- **The index is rebuilt all or nothing**, one `IndexBuild` per attempt (its commit, source, and `reader`, a digest of
  the code that read it: a refusal binds only that code); outside it a node is named by id, no foreign key. (to 12-30)
- `GET /api/nodes/{id}` (by any name it has had; neighbours, resources, questions, the body as `blocks`), `/api/routes` (with
  `missing_goals`, `total`), `/api/search`, `/api/topics`, `/api/explore`, `/api/health`; 404 for a miss,
  503 before any build; error bodies carry a `code`. (09-19 to 11-16)
- **An indexed node is one JSON document of its `Node`**, kept as text (jsonb drops exponents);
  `code_api/content/live.py` reads a build once and holds it. The API sends the content classes themselves; views
  only where something is computed or hidden (figures, problems, review questions). Exam pools are drawn
  from a seed (`/api/nodes/{id}/exam?seed=`, `/api/exam` for ≤ 15 topics). Review sends a question whole,
  its key `hidden()` with its rationale and claim until answered. (12-18 to 12-28)
- **The learner's problem** (`code_api/content/problems.py`): `NodeOut.problem` has a `version`; `…/problem/dataset` and
  `…/answer` run the kit, keep nothing, never send the answer (CA0009–12); 120 an hour an address. (11-09, 12-28)

## Accounts (`code_api.accounts`)

- **django-allauth, headless**; `/api/me` hands out the CSRF cookie (#234). A user: email, a `public_id`, no role
  (a learner) or author < reviewer < operator; the integer key never leaves the database. **An operator adds
  people and hands each a password link** (once, three days, a newer one ends it; `createsuperuser` makes the first);
  Settings opens sign-up, 13+, only with mail that reaches people. `accounts.people` is the one writer, and logs each change. (10-05 to 12-30)
- **`studio(min_role)`** gates Studio: 401 `CA0101` (before CSRF), 403 `CA0102`; the last operator stays one. (10-05)
- **`/api/account`**: rename, export, delete (it anonymises the row, after a recent sign-in, CA0113, and takes the
  person's chats with it). An operator's links end when they stop being one. (12-03, 12-30)

## Learner evidence (`code_api.learning`, `apps/web/src/learner/`)

- **An append-only log, written in the browser first** (IndexedDB, for good at version 1; else memory), adopted at
  sign-in. **Both sides work out one fingerprint of its ids** (`/api/me`'s `evidence`): unequal, `reconcile` exchanges
  what is new, then if need be reads the whole log. Answers leave a browser only at *Sign out*, once equal. Every
  call names its account (CA0117). No entry is dated before the log it joins; any date is taken. (12-30)
- **Only the browser reads an entry** (`known.ts`; `readable` leaves out what it cannot); the server keeps any with a
  UUID, ≤ 16 KB. Kinds: answer, shown, known, forgotten; unsure (v2), tested (v3), route (v4). Known means every check
  right (a problem's is `problem:<kit>`), or *I've got this* on a node with none (CS0340); it ends with *I've
  forgotten this* or a failed self-test. Links carry only the URL's `known`. (12-15 to 12-30)
- A page reads only the entries of whoever is signed in; a failed `/api/me` reads the signed-out log and
  syncs nothing, and a later failure signs nobody out. Studio never imports `learning`. (12-15, 12-19)
- **Placement**: best of three a topic, from the level named, marking nothing known. **Self-tests**: solid,
  shaky or not yet per topic, never a score; *not yet* forgets the topic (#549); its place is kept. (12-18, 12-19)

## The apps (`apps/api`, part 10)

- **Twelve apps use one another only through `services`** (its `__all__`), along `tests/guards/apps.py`'s
  NEEDS graph, with no cycle; each AppConfig names its routes, beat and hooks, so `api.py` and `celery.py`
  name no app. **One writer per state** (WRITERS, LOGS), held statically and at run time (`apps/api/tests/writes.py`,
  which sees row locks and threads). **`api.py` resolves ids; services take rows and return domain values**
  (`test_service_values.py`); a list costs the same queries for one row as for many. (12-23, 12-26)
- **Every model run is a `Job`** (`code_api.jobs`): one state machine (queued, running, succeeded, refused, failed,
  stuck, cancelled), one stuck rule, deadlines that grow with a site's timeout, pruned after 30 days. (12-22)
- **One edit endpoint**: every draft change is one `POST …/edits` of an edit command (`code_schema.edits`),
  with receipts (`provenance.py`) and a dry run the composer and the Problem tab ask while typing. (12-21, 12-22)
- **States are choices** (`TextChoices`, else a `Literal`), labelled once and sent as `x-vocabulary`; requests and
  connecting texts move only by their `MOVES` tables, as drafts do; `jobs.send` queues the ten sites' runs. (12-28)

## Drafts (`code_api.drafts`, `code_api.review`)

- **A draft is a working copy of one node**, opened from the index or new; one live draft (open,
  submitted, approved) per node. Its state moves only by `MOVES` (`moving`, `Move.done`); `Look` is one
  request's view of it. It keeps its node's digest; its folder is the index's (`folder_of`). **A save is one edit, one `Revision`**, or none: stale is 409
  CA0203; the files must re-read as exactly the edit (CA0208, CA0210). (2026-10-05, 10-06)
- **Verify** runs the graph rules with every live draft over the index; a link to a new node's draft is CA0224, a
  warning. A draft is shown its folder's problems and those gone without it (#340). **The checklist** wants it
  clean, a level, a resource and four exam questions, with each question's checks. (10-05 to 10-16)
- **Review** (`code_api/review/_steps.py`): submitting needs the checklist and the latest revision and freezes the draft
  (409 CA0211). A reviewer gives a **verdict per key** (`code_api/review/_keys.py`: the node, each block, try, resource and
  exam question; `Verdict` rows), approves the draft once every key is approved and every question answered,
  or **sends it back** with requests per block or a reason; reject is gone. Each transition takes the row
  lock; `DraftEvent`, the append-only log, replays to `Draft.state`. (2026-10-06, 10-14)

## Landing (`code_api/landing/_batch.py`)

- **An operator lands approved drafts as one commit and one PR** by the App's Git Data API (`comeni-code-studio`,
  login *studio-app* in the content repository): no checkout, auto-merge on, off unless `CODE_GITHUB_APP_*`, no
  email in provenance. It first brings the index to `main`'s head: a rename is followed, a changed or removed node's
  draft dropped (CA0306–7). **A draft is in one live landing** (a failed one holds its drafts until closed), which keeps the repository it began in; the GitHub App is linked in Settings (`_link.py`), and `.env` wins; a batch carries every draft its links need (CA0312); Ready rows name their `needs`. (to 10-21)

## Following content (`code_api/landing/_follow.py`)

- **One reconciler, `follow(source)`** (beat, the poller, `rebuild_index`, a worker's start): the source offers what it has, best first,
  and the first that builds is shown; one lock. `GitHubSource` (the writing site) follows `main`, falls back to the last good, and marks
  drafts **`landed`**; `FolderSource`; `PackageSource` (`CODE_CONTENT_PACKAGES`: an address asked daily, or `files` by hand) keeps ≤ 2
  published packages in Postgres. **On that site `authoring` is false**: writing is CA0118, Studio is Tracks, AI, People. (10-06, 12-30)

## AI (`code_api.ai`, M5.1)

- **One in-process LiteLLM door** (1.105.1; only `ai` imports it): declared sites, per-site models, caps
  and settings, encrypted keys, the Models/Usage page; `.env` locks the default; keyless hosted calls
  refuse; learner records discard identity, no prompt logs; tests make no model call. ChatGPT tokens are Code's
  (shared folder, Redis locks); live sign-in unverified (#461). Prices ship with it (#640). (to 12-30)
- **Drafting (M5.2)**: Redraft, Suggest a resource and figure Ask make proposals; nothing changes a draft
  before the author's Keep. **Scores (M5.3)**: a fresh judge on a versioned rubric, one bounded redraft,
  bound to revision and digest, Studio only; a scored key needs agree/disagree before approval. (11-16)
- **Goal suggestions (M5.4)**: ≤ 3 ids from search and *related* peers, else plain search, anonymous; past 20 an
  hour an address the model is skipped, not the page (#595). **The assistant (M5.5)**: private, one open draft a
  session; it only proposes. (to 12-28)
- **Kinds are classes**: `code_api.assist._kinds` (block, resource, figure), `code_api.ai.connections` (hosted,
  self-hosted, ChatGPT); `ai.prompt(id)` reads every prompt; the AI routes only route. (12-28)

## Requests, tracks and skeletons (M7, `code_api.requests`, `code_api.tracks`)

- **Requests**: learners submit an unresolved search (idempotent receipt, hourly bound); a person accepts,
  merges (into a node or a live request), declines or snoozes, versioned and logged; **grouping only
  suggests**; asking after a decline links the old request (#505). **Implementing (S8)**: an author and a
  reviewer, a normal draft; ranked by route attempts blocked, then demand. (11-16, 12-03)
- **Connecting text**: one bundle per goals, with no learner state (#506, #507), labelled unreviewed,
  hidden on a graph change; a failure is retried after 15 minutes. **Tracks (S9)**: a reviewer
  passes each text but their own; stale tracks leave the catalogue. GETs never write. (to 12-03)
- **Skeletons (S18)**: an outline → ≤ 20 stubs, ≤ 4 needs each, judged, mapped by a person → Requests. (11-16)

## The weaver and search (`code-weaver`, pure)

- `weave` walks *needs* back from the goals, by region then first-reached, byte-identical; levels never
  change a route; known topics end it and `forgotten` ones come back. The web's one walk is
  `apps/web/src/graph/RouteGraph.ts` (one per answer), held to `weave` by `tests/fixtures/needs-cases.json` in both
  languages. `find` ranks topics with no model. (09-19 to 12-26)

## The web app (`apps/web`)

- React Router: `/` leads to the route last opened, else `/start` (L1); `/route` is Home (L3, L4): tabs, up next, Map
  | List; `/node/:id` (L5), `/placement`, `/test`, `/knowledge` (L9, a list by subject), `/explore` (L12, tracks over
  topics; rows and facets at ~12 tracks), accounts, `/studio/*`. Page state lives in the URL. (09-21, 10-07)
- `safeNext` keeps returns on the site. **Studio has one gate**: `STUDIO_PAGES`, each page and its role. (to 12-03)
- **The workbench (S3)**: `studio/editing/` (`edits.ts` commands by `useDraftEdit`); editors save when left, a
  click during a save waits (#255), Checks are asked only while shown. (10-09 to 12-23)
- **One of each control**: `apps/web/src/ui/`'s `Tabs`, `Segmented` and `Field` (a field's hint and errors wired to its
  control), held by `ui.test.ts`; **the folders import downward only**, in `apps/web/src/folders.test.ts`'s layers. (12-23)
- **Review (S6)**: the queue, a colourless word diff, a verdict per key, bulk approval. **Land (S10)**: Ready, landings
  (a moving one asked every 15 s), Close, main and the index. (10-14 to 10-16)
- **Problems**: `node/Problem.tsx` (a seed per browser); the Problem tab (S5), a form over
  `problem.yaml` (`yaml/document.ts`) with an explicit Save. (11-09 to 11-13)
- **Formulas**: KaTeX 0.19.0 strict in a `try`, bounded; unreadable shows as source. **The exam builder**:
  `ExamEditor`, `ExamSidePanel` (as `TestQuestion` asks it); `AnswerEditor` for both. (10-13, 10-16)
- **Figures** (`apps/web/src/figures/`): one *Figure N* sequence; Vega lazily, as SVG (#371); `FigureAnswer`
  picks k-mers along arrows. **The composer (S4)**: Choose, Data, Interaction, Describe over a `yaml`
  document edited by ops, untouched lines kept (#385), checked by the server's dry run. (10-16 to 12-22)
- **One of each**: `sendJson` writes (`sendForm` uploads), `useMe`, `api/queries.ts` (every key and hook),
  `common/url.ts`, `ErrorNotice`; `test-kit.fixture.tsx` fakes fetch. Changes are `useMutation`s over its
  fetchers; parts are keyed rather than reset by effects. (09-21 to 12-29)
- **Access**: errors are `role="alert"`; `usePageTitle`; navigation focuses the `h1`; keys need a `ShortcutScope`. (12-29)

## The stack, CI and guardrails

- The Compose stack runs on 127.0.0.1:8090 (`ops/stack-check.sh`); a CSP on the app's pages, not `/api/`, with no
  `form-action` (GitHub sign-in). CI runs `python`, `web` and `stack`; test names stop at 300 characters. In
  `comeni-code-content`, `review` passes Studio's app and `MAINTAINERS`, others a maintainer (#102). (09-21 to 11-13)
- **`CODE_WEB_ORIGIN` is the address**; hosts, cookies and nginx follow it, and off this computer the example key is
  refused. nginx ends HTTPS by `CODE_TLS` (`auto`, `files`, unset behind a proxy); `ops/address/check.sh` tries all
  three. It alone logs visits: no query, no token. Limits count a signed-in person as themselves. (12-30)
- **Every guard has a planted case**; a rule written in both languages shares a fixture in `tests/fixtures/`. (12-29)

## Decided, and not to reopen

- **Khan Academy is linked, never embedded** (#76); skeletons use open outlines. (09-17, 09-29)
- **Five content levels** describe nodes, never learners; accounts 13+ until a consent spec. **Self-tests** from exam pools
  are v1's mastery system. **A stale invariant may change** when the product is better for it (8 was, 9 stands). (09-17, 12-03)
- **A release is a whole number**, [made by a button](../internals/releasing.md); its migrations never change. **A site installs
  from its one archive** (`ops/site/`), whose `site` script backs up, restores, opens and upgrades it; its secrets are never in `.env`. (12-31)

## Open

- **First landing (#324)** follows M8 and the walkthrough; the operator narrows the app to
  `comeni-code-content`. The App's key is lost: find or reissue it. (11-16 to 12-03)
- **Before production**: `CODE_SMTP_*`, and a GitHub OAuth client for learners. **The canvas** lacks M8's boards:
  which account holds it is not known. *What you know* was planned as connected maps (L9). Walk S7's *asked before*
  line, route bridges, the Account page, signed-in Join, GitHub sign-up and CS0340 in Checks. (12-03, 12-15)
- **Unplaced**: citations (W5.1's `cite`, S3's Sources), the Graph screen (S2), pruning `IndexBuild` rows,
  R8's questions. An answer's `stepBack` stays null until step backs are built (#606). (to 12-29)
- **Deferred**: #131, #134, #176, #188, #189, #203, #204, #216, #217, #234, #235, PR #139's minors; **#260 … #407, #421,
  #433, #442, #539 at the end of the MVP's first loop**. The refactor and the second audit deferred nothing. (to 12-29)

## Known traps

- **Trust a check's exit code**, not a pipe's; use CI's env; run tests/repo and the guards before a commit (links:
  tracked files only). Concurrent pytest runs need a database each. (to 12-30)
- **Compose rebuilds nothing by itself**: `rebuild_index` after a fixture change (and migrations 0007, 0009),
  `--build` after code, reload the browser; restart Postgres/Redis after reboot. A rebuild breaks `vite preview`.
- **An app declares every workspace package it imports**. **Stop a server by its PID**, never `pkill -f`; ports
  with `ss -ltnp`; 8000 is another project's. Pin `accounts` in migration tests. (09-17 to 12-29)
- **`comeni-code-content` holds no nodes yet**; its `code-schema` is pinned, and `comeni-code-packages`' apart. A walk that must not
  reach GitHub: an `.env` leaving the app out, Compose's worker and beat stopped (#337). (09-18 to 10-16)
- **Browser walks**: CDP on port 0 with `DevToolsActivePort`; `force_login` (container `SERVER_NAME="localhost"`);
  Enter is `text: "\r"`; multi-node drafts (CA0202); screenshot headless (Dark Reader); a signed-in session never
  shows sign-in. Stubbed web tests miss schema errors. (10-16 to 12-29)
- zsh: an unquoted `$var` never splits. `Closes #1, #2` closes only #1. CI may need a PR reopen; nginx forwards
  `Host $http_host` for CSRF. GitHub compares ≤ 300 files. Celery acknowledges delivery; `on_commit` needs
  `robust=True`; tarfile `data` drops a leading `/`. (10-05 to 10-07)
- **A query that failed is pending again as each reader mounts**: never unmount on pending. A page test needs
  `EvidenceSync` to sync; `useBlocker` needs the data router (`renderAt`); `userEvent.type` reads `[`, `{` as
  keys: double them. React Router moves in a transition. A `fieldset` needs `min-w-0`. (10-07 to 12-19)
- **`select_for_update()` with `select_related` locks every joined table**: lock `of=("self",)`. Tailwind 4:
  third-party CSS in `layer(base)`. Ninja silently replaces a schema of the same name; fixed routes precede
  `{param}` ones. (10-05 to 12-26)
