# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

# Comeni Code

**The learning platform of the comeni-project**, beside
[Comeni Labs](https://github.com/comeni-project/Comeni-Labs) and
[comeni-registry](https://github.com/comeni-project/comeni-registry). Labs' own `CLAUDE.md` says
*"Comeni-Code is a separate repo: the learning platform. Do not build it here"*; this is that repo.

**Where the work is: [`docs/notes/now.md`](docs/notes/now.md)**, then any entry in
[`docs/notes/journal/`](docs/notes/journal/) (those are not compacted yet). This file holds what
stays true between tasks; history is in the journal, never here. It is held to 300 lines by
`tests/repo/test_doc_sizes.py`.

**First-time setup** (from the repository root, where every command runs):

```
cp .env.example .env                   # local values for every CODE_* variable
docker compose up -d --wait postgres redis   # Postgres 18 on :5433, Redis 8 on :6380
uv sync --locked --all-packages
uv run python apps/api/manage.py migrate
```

**Two ways to run it.** The whole stack in Compose (migrate, api, worker, beat and web beside
Postgres and Redis): `docker compose up -d --wait`, then open http://127.0.0.1:8090. For
development, keep only `postgres redis` in Compose and run the API, worker, beat and `npm run dev`
natively (below). **`docker compose down -v` deletes the development database;** to stop just the
app services, `docker compose rm -sf migrate api worker beat web`.

**Node 24 for the web app**: `engine-strict` refuses any other, so put Node 24 first on `PATH`
and check with `node --version`, then `cd apps/web && npm ci`. On Fedora, `nodejs24` installs
`node-24`, `npm-24` and `npx-24` beside Node 22; link them as `node`, `npm` and `npx` in
`~/.local/node24/bin` and put that directory first on `PATH`.

**Commands** (CI runs exactly these):

```
uv sync --locked --all-packages     # install the workspace (Python 3.14)
uv run python apps/api/manage.py check                              # Django's checks
uv run python apps/api/manage.py makemigrations --check --dry-run   # models match migrations
uv run python apps/api/manage.py export_openapi_schema --api code_api.api.api --sorted --indent 2 --output apps/api/openapi.json   # after any API change, then npm run api-types in apps/web
uv run python apps/api/manage.py collectstatic --noinput            # fills CODE_STATIC_ROOT
uv run python apps/api/manage.py rebuild_index --root tests/fixtures/salmon   # fill a local index; exit 0/1/2; --package FILE shows a published one
uv run celery -A code_api worker -l info                            # background worker
uv run celery -A code_api beat -l info                              # scheduler (separate process)
ops/stack-check.sh                  # check a running Compose stack through web (CI runs it)
ops/address/check.sh                # the stack at a real address, in its own project: HTTPS, renewal, proxies (CI runs it)
uv run ruff check .                 # lint
uv run ruff format --check .        # formatting (also Python blocks inside Markdown)
uv run mypy                         # strict types over packages/, apps/api/, tests/ and ops/
uv run pytest                       # all tests
uv run code-schema validate ../comeni-code-content   # the node format; content CI adds --since <the content before>, for ids
uv run code-weaver route salmon --root tests/fixtures/salmon   # weave a route; exit 0/1/2
uv run code-weaver find "why my reads don't map" --root tests/fixtures/salmon   # the candidates a goal is picked from
uv run code-schema explain CS0201   # what a diagnostic code means, how to fix it, and why
uv run code-schema diagnostics --write docs/reference/diagnostics.md   # after editing diagnostics.yml
```

**Web commands** (in `apps/web`, on Node 24):

```
npm run lint        # Biome: lint and formatting
npm run typecheck   # TypeScript 7, strict
npm test            # vitest
npm run build       # vite build
npm run dev         # http://127.0.0.1:5173
npm run tokens      # regenerate src/styles/tokens.css after changing .design/tokens.json
npm run api-types   # regenerate src/api/schema.ts and vocabulary.ts (lists and limits) from openapi.json; `npm run figure-types` after a figure schema changes
```

**`npm run dev` proxies `/api` to `CODE_WEB_API_ORIGIN`** (default `http://127.0.0.1:8000`, where
`runserver` listens). Run the API, worker and beat too, or the health page says what is down.

**A list of words has one home**, `code_schema/vocabulary.py` (or its enum); the web takes lists and
limits from the generated `api/vocabulary.ts`. `tests/guards/one_home.py` finds a second copy.
**A refusal is a class**: a `DomainError` (`code_api/errors.py`) holding its code, status and sentence,
raised where it is found; no route builds an error answer. `tests/guards/test_refusals.py` checks it.
**Adding a pure package** means declaring its allowlist in `tests/guards/purity.py`, two partial
checks (static imports and a runtime audit hook) whose honest claim is their union.

**Settings come only from `CODE_*` variables**, read by `code_api/config/env.py`; nothing else reads the
environment. **The address is one setting**, `CODE_WEB_ORIGIN`: hosts, cookies, links and nginx follow it. mypy and
pytest load the settings, so they need `.env`. `django_db` tests need Postgres, and tests that use Redis Compose's `redis`.

**Read first, in this order:**

1. This file.
2. [`docs/notes/now.md`](docs/notes/now.md), then any entry still in `docs/notes/journal/`.
3. **The tutor spec, `docs/superpowers/specs/2026-09-17-code-as-tutor-design.md`: the current
   statement of the product** (T-sections): Code as the tutor on top of existing material,
   outside resources, skeletons, step backs, evidence, block scores, and what is deferred.
4. The architecture spec,
   `docs/superpowers/specs/2026-09-17-comeni-code-architecture-and-roadmap-design.md`, which you
   build from: R1 stack, R2 repository shape, R3 content flow, R4 phases M0–M8 with *done when* (M9 dropped),
   R5 how a phase is built, R7 what part specs decide, R8 open questions.
5. As needed: the 2026-09-16 spec (W-sections: weaving, pages, AI, identity) and the 2026-09-02
   spec. **The newest spec wins** where they disagree. Finished part specs and plans are in
   `docs/superpowers/specs/archive/` and `docs/superpowers/plans/archive/`; the research is in
   `docs/notes/research/`.
6. [`.github/CONTRIBUTING.md`](.github/CONTRIBUTING.md) for commit and pull-request style.

## The claim

> **You learn the thing you are about to run, and every sentence says where it came from.**

Code promises **provenance, not reproducibility**. Prose is written by models and people; do not
describe it as deterministic. The *route* is deterministic; the words are not.

## The model, in one paragraph

**Code is the tutor on top of material that already exists, for self-directed learners at every
level**, from first steps in a science to research. Each node has a content **level**, which
shapes depth, tone and examples, not the product design. Khan Academy serves school-age learners
inside a school system; Code builds the route and does the structuring a teacher would. It does not try to out-write Khan
Academy; it organises the best existing teaching into the right order for one learner's goal.
Nodes are standalone topic pages, reviewed by a person and reused everywhere, and each points
outward to the best existing video or reading. A learner's goal resolves to one to three target
nodes; the route is a pure walk over the nodes' directed *needs* links, so courses build
themselves. The loop is diagnose (placement), sequence (weaver), explain (node and resources),
check (with hints), step back when an answer reveals a gap, review, and self-tests whose
per-node results confirm what the learner knows. AI proposes targets,
links, skeletons from public course outlines, page drafts, figure data and short connecting text,
and a judge model scores every drafted block; AI never chooses the route. Missing nodes and
unknown goals go to a request queue, and only a person moves them on.

## Invariants

These are the design's load-bearing rules. A change that breaks one is a new decision, made in a
spec, not in code.

1. **The route is computed, not generated.** Same graph, goal and learner state → same route.
   A model is involved only in suggesting targets, which the learner confirms.
2. **Only *needs* links build routes.** *Goes deeper* and *related* change what a page offers,
   never a route. *Needs* links may not form a cycle. **v1 has three kinds** — what comes before,
   what lies below, what stands beside (W3.2) — **each with a reason**; anything else is derived
   (*needed by*), a block, or a region. Two optional paths (*helps*, *any-of*) are designed in W3.2
   and wired only when content needs them; neither ever changes a route unless the learner opens it.
3. **A node reads correctly with no route around it.** Only the connecting text varies per route;
   node bodies never do.
4. **Nothing leaves the request queue without a person.** Models may propose and group requests;
   they may not accept, merge or decline them.
5. **AI drafts, people approve.** Model-written text that reaches a learner unreviewed carries a
   *not yet reviewed* label. Nobody approves what they drafted — except an operator, with a stated
   reason, logged and marked *self-approved*, so a team of one can land (M4.5). A block judge is a
   fresh call with no drafting conversation; it may use the drafter's model (#451). Automatic
   deployment of high-scoring blocks is deferred until judge–human agreement is measured (T8.4).
6. **Content is validated blocks.** No free HTML, script or styling from an author or a model;
   figures are library components filled with data; images carry author and licence or are
   refused; outside resources are `resource` blocks with a recorded licence, embedded only from
   allowed providers.
7. **Models are called only at declared sites** (spec W9, tutor spec T13.1): goal suggestions,
   page drafting, figure data and problems, connecting text, request grouping, assistant chats,
   skeleton drafting, resource suggestion, block evaluation. Adding one is a reviewed change. All
   calls go through one LiteLLM gateway.
8. **Learners never chat in v1.** Learner-facing calls: goal suggestion and connecting text (shared
   per goals, no learner state), capped, the page whole without them. A chat needs its own spec.
9. **Authors see aggregates, never an individual learner.**
10. **No streaks, XP, badges, leaderboards, hearts or backlog counts** (first spec, §9). A number
    may be a measurement, never a prize. Block scores are never shown to learners.
11. **Settled spends no colour.** One meaning per colour across Code and Labs (spec W10).
12. **Learners only ever see metro maps.** Neighbourhood and box drawings are Studio tools.
13. **Code organises; it does not copy.** Others' material is linked, or embedded where its
    licence allows. Nothing is scraped, and no model is fed content whose terms forbid it; Khan
    Academy is used by people, as a reference and as linked resources (tutor spec T5.3).

## Words

Use the vocabulary in §3 of the first spec and W3.2 of the second. In particular: **node**, never
"module" (a module is an nf-core process in Labs); **track** is a reviewed woven route; **goal**,
**needs**, **goes deeper**, **related** (*peers* — what a learner might read **instead of** this
node, at most four; never a loose "see also"); **needed by** (derived, never authored);
**resource** (an outside video or reading attached to a node); **skeleton** (draft node stubs and needs links from a public outline — never a track);
**known** (a learner's state for a node, backed by stored evidence); **score** (a judge model's
rating of a drafted block, Studio only); **step back** (a detour to a prerequisite after a wrong
answer); **send back** (a draft returned to its author, with the reviewer's requests per block or
a reason); **self-test** (an exam a learner generates from node exam pools, graded automatically,
with results per node — never a grade or a certificate); **level** (a node's content depth:
*First steps · Foundations · Introductory · Intermediate · Advanced* — it describes the node,
never the learner; stages of education such as "AP" are for authors' writing guides only).

## Decided, do not reopen (architecture spec R1)

- **Backend:** Django + Django Ninja. **Web:** React + Vite + TypeScript + TanStack Query +
  Tailwind, with the hybrid identity tokens from `.design/tokens.json`.
- **Infrastructure:** Postgres, Redis, Celery with celery beat, Docker Compose. One LiteLLM
  gateway, arriving at M5.
- **Pure packages** in `packages/` (`code-schema`, `code-weaver`; later `code-figures`,
  `code-problems`) import no Django, no HTTP client and no model library.
- **Content:** drafts are stored in Postgres. Approved content is stored as files in the
  comeni-project/comeni-code-content repository (sibling checkout `../comeni-code-content`), one
  folder per node: `node.yaml`, a MyST `body.md`, an optional `exam.yaml` and YAML data files.
  Content lands through a pull request that auto-merges when its CI is green. The writing site's
  worker follows that repo's `main`; any other site shows published packages (chosen in Settings).
  **Tests use `tests/fixtures/` and never read the real content repo.**
- **Accounts:** django-allauth (ORCID, GitHub, email/password), with a session cookie.
- **Labs** (`../Comeni-Labs`) is a reference for its purity guard (`tests/guards/`), CI and repo
  shape. **Read it; never import from it.**

## Building a phase (architecture spec R5, required)

1. **No mega plans.** Never write a plan for a whole phase or for the product.
2. **Split the phase into parts**, each one buildable and reviewable in a few sessions. The
   parts list goes in a new journal entry, not in a document of its own.
3. **Each part gets a short spec** in `docs/superpowers/specs/YYYY-MM-DD-<part>-design.md`: what
   the part does, the decisions it needs (R7: module names, and tooling inside the stack such as
   the workspace tool, test runner and lint), and the alternatives rejected.
4. **Stop for the operator's approval** of the parts list and the part spec before planning.
5. **Then a specific plan** in `docs/superpowers/plans/YYYY-MM-DD-<part>.md`, with ordered,
   test-first steps. **Build it test-first**, check it against the phase's *done when* (and its
   board, if it has a screen), then write a journal entry. Then start the next part.

Use the superpowers skills: brainstorming for a part spec, writing-plans for its plan, and
test-driven-development and executing-plans for the build. Drive the work yourself; use
subagents only for review or for a second opinion on a design.

**Estimates:** if one is wrong by more than about double, stop and say so, with options. Do not
push through.

## Working here

- **Every defect gets a GitHub issue first**, mechanical ones too. *Mechanical* (the code is wrong
  against what was agreed): fix test-first, close citing the commit. *Protocol* (a rule or a
  promise needs deciding): options to the operator, the choice commented on the issue and labelled
  `decided`, then built. The loop, the labels and the decision comment are in
  [`docs/internals/walking.md`](docs/internals/walking.md). **Unsure means protocol.**
- **The task tree is issues:** a parent issue per phase, each part a sub-issue. The parts list is
  still argued in a journal entry (R5).
- **Decisions go in specs**, with the alternatives rejected. Edit an older spec only to point at
  the newer decision. Finished part specs and plans move to an `archive` folder beside the live ones.
- **Sessions go in the journal**, append-only. **Compact it** when a part or phase closes, or at
  five pending entries, by [`docs/notes/compaction.md`](docs/notes/compaction.md). Never point at
  an entry by name; point at `now.md` and the journal directory.
- **Guards must be watched failing** against the defect they guard before they are trusted.
- **Screens are generated.** Change `.design/build_pages.mjs`, `.design/_identity.mjs` or
  `.design/tokens.json`, then run `node .design/build_pages.mjs`. Never hand-edit a `.dc.html`.
- **Token values live only in `.design/tokens.json`.** After changing one, also run
  `npm run tokens` in `apps/web`; a test fails until the committed `tokens.css` matches.
- **Screens are compared with the published canvas in a browser**, at the page's real width, in
  light at 1440 as well as dark — never with a board regenerated in the same change. The canvas
  is at https://claude.ai/artifact/1NUmoDUfo1x2oZ7ywhvCxx.
- **Research is cited** in the spec that uses it.
- **Commits** follow the house style: `docs(spec): …`, `design: …`, `feat`/`fix`/… for code. One
  logical change per commit; the body says why.
- **Branch for work** (`feat/…`, `docs/…`, `ci/…`); never commit to `main`. Merges go through
  pull requests. Commit and push only when asked, or when the approved plan says to.
- **`main` takes only pull requests with green checks, in this repository and the content
  repository, for everyone** (rulesets in `.github/rulesets/main.json`, no bypass). Required checks
  are named in the ruleset: renaming a CI job means changing the ruleset in the same change. Wait
  for checks with their exit code (`gh pr checks --watch > log; rc=$?`), never through a pipe.
- **Attribution:** end commits with a `Co-Authored-By:` line naming the Claude model in use
  (`noreply@anthropic.com`), and pull-request descriptions with
  `🤖 Generated with [Claude Code](https://claude.com/claude-code)`.
- **Confirm outward-facing actions first:** GitHub settings (rulesets, merge settings and other
  repository settings), creating repositories, publishing.
- **Do not build Labs features here**, and do not build Code inside Labs. **No code is shared
  between the two repositories** — philosophy, layout and identity only.
- **Pure packages stay pure.** `packages/` imports no Django, HTTP client or model library;
  `tests/guards/` enforces it.

## Environment

Linux. `gh` is authenticated for `comeni-project`; Docker, Node and `uv` are installed. Claude in
Chrome is installed, so look at pages in Chrome with the published canvas open in another tab;
`firefox --headless --screenshot` is the fallback.

## Layout

Target shape (R2): `packages/` (pure), `apps/api/` (Django), `apps/web/` (React),
`tests/fixtures/`, `compose.yaml`. Today the following exists:

```
.design/                  design canvas generator and its output
.env.example              local values for every CODE_* variable
.github/                  contributing, security, templates
.github/workflows/        ci.yml; release.yml, the button that publishes a release
apps/api/                 the Django project, code_api: apps that use one another only through `services` and `schemas` (`tests/guards/apps.py` holds NEEDS, the graph, and WRITERS, each state's one writer; each AppConfig names its routes, beat, hooks and settings) — installation/ (what an operator sets on the Settings page: a `Group` of `Option`s, read when used, `.env` wins; mail.py sends by it), accounts/ (roles, judging, Personal; people.py, the one writer of who has access), ai/ (the gateway; claim; prompt; connections.py, a class per connection kind; _settings.py, the AI page), jobs/ (every model run a Job; send queues it), content/ (the index, one document per node, read once per build; api/ its routes), learning/ (evidence), drafts/ (a draft: MOVES and moving, the one writer of its state; Look, one request's view; the save; DraftPart), landing/ (_link.py, the GitHub App linked in the app; land in main, follow main or the published packages, GitHub), assist/ (proposals — _kinds.py, a class per kind —, scores, the assistant), review/ (verdicts, the queue), requests/ (open_request, triage, implementing, skeletons; _moves.py, the one writer of its state), tracks/ (connecting text, its _moves.py; named tracks), backups/ (restic; restore, open; _upgrade.py), health/; site.py (what this site is: lessons written, sign-up open, mail sent), mounts.py, notices.py (what needs an operator), steps.py (what sets a site up), config/prepare.py and volume.py (a site's secrets; `databases`, which belongs to which release), errors.py, rates.py, codec.py, sorting.py, secrets.py (sealed), api.py and celery.py name no app; openapi.json, tests (writes.py: the run-time write guard); its Dockerfile is the API, worker and beat image
apps/web/                 the React app (Vite, React Router, TypeScript 7, Biome, vitest); its folders import downward only, in the layers `apps/web/src/folders.test.ts` lists: ui/ (the one Tabs, Segmented and Field; `apps/web/src/ui.test.ts` guards them and the one walk), common/ (url, levels, words), body/ (a body's blocks, prose, formulas, grading), graph/ (RouteGraph, the needs walk, held to the weaver by tests/fixtures/needs-cases.json), learner/ (the evidence log, what it makes known, its store, sync and fetcher; sitting.ts, a self-test's place), start/ (L1, Home), route/ (L4 and L3: tabs, up next, the map with its pure layout; states.ts), knowledge/ (L9), explore/ (L12: rules.ts, its Catalogue), node/ (L5, drawn block by block; try questions with their TRYING table; TestQuestion and answering.tsx's TESTING; an answer kind's rules are one record in body/grading.ts), figures/ (each kit's drawing, RENDERERS), requests/ (a learner's request), placement/ (L2: next.ts), selftest/ (L13: assemble.ts, results.ts, the page), exam/ (one exam question asked and graded), account/, yaml/, studio/ (shared/ — refs, saved views —; editing/ — edits.ts, useDraftEdit, MarkdownField, what the pages share for editing —; composer/ asks the server by a dry run; problem/ (S5); people/; settings/; drafts/; review/ (S6); land/ (S10); ai/, assistant/, drafting/ (M5); requests/, implementing/, skeletons/, tracks/ (M7); workbench/ — one draft's tabs, the preview and Checks, the Exam pool's builder —; the shell from pages.ts), health/, identity/, layout/ (the top bar, its account menu, NoGoal), api/ (the fetchers, auth.ts, accounts.ts, queries.ts: every query key and hook); its Dockerfile builds the nginx image
compose.yaml              the whole stack: postgres, redis, migrate, api, worker, beat, web
ops/, .dockerignore       release/ (the Release button's scripts, the migration check, licences.json: what we may send on); nginx for the web image (nginx.conf, app.conf: what is served, servers.sh: written at start), stack-check.sh, address/ (the stack at https://code.test), site/ (what an institution installs: Compose file, README, site (its script), pack.py, check.sh, upgrade.sh: an upgrade made to fail); what stays out of images
docs/index.md             documentation map
docs/design/, docs/internals/, docs/reference/  how screens are made; how work is run: walking.md (issues, labels, decisions), releasing.md; diagnostics.md, generated, and data-sheet.md
docs/notes/now.md         what is true now; read first
docs/notes/journal/       session records, append-only; archive/ holds compacted ones
docs/notes/research/      studies decisions were built on (the Khan Academy report)
docs/superpowers/specs/   design documents; archive/ holds finished part specs
docs/superpowers/plans/   one plan per part; archive/ holds finished ones
packages/code-schema/     pure: the node format (fields, links, resources, questions — answers of four kinds, choice, number, sequence, order, read, written and scored by answers.py —, blocks.py, a class per kind, read by body.py, the exam pool in exam.py, each question a title, a claim and a stem of blocks; files.py, a node's folder as one value, with its digest; packages.py, the published file; names.py and history.py, a node's names since its first, which is its id; records.py reads nested entries, each problem naming its question; question_rules.py, a question's checks; refs.py, an item's ref; edits.py, an edit as a command, and provenance.py, its receipts, typed), its validation messages and warnings, the canonical writer
packages/code-figures/    pure: figure schemas as data, their validator; a kit is a `FigureKit` class (kit.py), registered as defined
packages/code-problems/   pure: problem kits, each a `Kit` class (generate, solve, check, mistakes), splitmix64, the 20-seed self-test (M6.7); questions/, the kits an exam question is drawn by (M8.6)
packages/code-graph/      pure: rings, the one cycle finder; the standard library only
packages/code-weaver/     pure: Graph, weave, find, and the route and find commands (M2, M3 part 2)
tests/figures/            code-figures' tests; served.py writes tests/fixtures/figures/served.json, what the web's tests read
tests/guards/             purity guards, their helpers and planted fixtures
tests/repo/               repository checks: links, doc sizes, doc paths, app dependencies
tests/fixtures/salmon/    (`SALMON` in tests/places.py; the API's `indexed` fixture) 26 real nodes and providers.yaml, no background to Salmon; the weaver and the API load them
tests/graph/, tests/schema/, tests/problems/   code-graph's, code-schema's and code-problems' tests; nodes are built in tmp_path or read from fixtures, never from content
tests/weaver/             code-weaver's tests; `fixture_graph` fills a Graph from the Salmon fixtures
```
