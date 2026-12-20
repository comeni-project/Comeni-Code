# Code audit, 2026-12-19

The operator asked for a full audit against five complaints: top-level clutter, unclear package and
module responsibilities, sloppy Python, wasted work, and hardcoding that makes every addition need
glue. This is the index, the findings and a proposed target. **No code was changed.** The target is a
proposal the operator has since agreed to (last section).

## Verdict

The complaints hold. The behaviour is well tested and the domain is well understood, but the code
was grown one milestone at a time and never re-cut. Five causes explain nearly everything:

1. **Types have no behaviour.** Blocks, answers, node files and figure kits are plain data, and every
   operation on them is an `if`/`match` chain somewhere else. One new block type touches about 20
   places.
2. **No shared core.** Errors, "who may do this", background jobs and rate limits are rebuilt in each
   feature, so features import each other for them.
3. **`studio` is nine features in one Django app**: 11,600 lines, 18 models.
4. **Nothing is loaded once.** Functions take an id or a draft and read it again, so requests parse the
   same node tens of times.
5. **The browser repeats the server by hand** for figures, grading, roles and the route walk.

## How it was done, and what it does not cover

Read by one person, with no subagents. Timings are from a throwaway test against the 26-node Salmon
fixture on local Postgres, second call, so caches were warm.

| Area | Lines | Coverage |
|---|---|---|
| `packages/` source | 9,200 | read in full |
| `apps/api/src` source | 15,500 | read in full, but for migrations |
| `apps/web/src` source | 29,500 | read in full, but for generated types and test fixtures |
| Tests | 40,800 | both suites run and timed, API coverage measured, shared helpers and a sample of files read; not read line by line |
| `.design/`, `ops/`, scripts | 4,200 | by structure only |

Suspicions about the running code were checked with throwaway tests, since deleted.

## 1 · Top level

Twenty-six tracked entries. Nothing is dead weight by size; what makes it look cluttered is files that
belong beside what they configure. Every move needs its references changed in the same commit.

| Entry | Finding | Proposal |
|---|---|---|
| `staticfiles/` | untracked output of `collectstatic`, 7.9 MB | write it under `.run/`; delete the folder |
| `conftest.py` | one hook, test-name length | stays: it covers both test trees, and two `conftest` modules fail mypy |
| `Dockerfile.api` | the web's is in `apps/web/` | `apps/api/Dockerfile` |
| `.nvmrc` | only the web uses Node | `apps/web/.nvmrc`; CI reads it |
| `CODE_OF_CONDUCT.md` | GitHub reads `.github/` | `.github/` |
| `CITATION.cff` | nothing is released to cite | delete until a release |
| `CHANGELOG.md` | no releases; repeats `now.md` | delete until a release |
| `.design/` | 79 files, about 70 generated; hidden, yet the web build reads its tokens | visible `design/`; stop tracking generated boards, **if** the canvas stays the reference |
| `LICENSE-CONTENT.md` | the licence of the content fixtures | keep |
| `docs/` | 248 of 267 files are archives | keep the decisions; drop archived plans and journals, which git holds (proposed) |
| `.dockerignore`, `.editorconfig`, `.gitattributes`, `.python-version`, `.env.example`, `compose.yaml`, `uv.lock`, `pyproject.toml`, `ops/` | used where they are | keep |

## 2 · Wasted work, measured

| Request | Time | Queries | Node parses | Body parses |
|---|---|---|---|---|
| Approve **one** block | **3,021 ms** | **527** | 100 | **2,917** |
| Open a review (one draft) | 1,456 ms | 266 | 50 | 1,465 |
| Review queue, **one** draft in it | 1,488 ms | 257 | 50 | 1,452 |
| A draft's checklist | 252 ms | 224 | 2 | 46 |
| Change one field | 106 ms | 33 | 3 | 79 |
| Open a draft | 54 ms | 19 | 1 | 28 |
| AI settings page | 33 ms | 39 | 0 | 0 |
| Learner: route, search, node, Explore | 2–10 ms | 1–7 | 0 | 0 |

**The learner's API is fine. Studio is not**, and it gets worse with every draft and node.

| Cause | Where |
|---|---|
| The judge's score is looked up per block, and each lookup reloads, re-parses and re-serialises the whole draft. Saving a verdict does it for every block, twice | `studio/review.py` `_current_score`, called by `_sheet`, `queue`, `set_verdicts` |
| `Node.blocks` and `ExamQuestion.blocks` are properties that re-parse the Markdown on every access | `code_schema/node.py`, `exam.py` |
| AI provenance recomputes every item's fingerprint inside a loop: one field changed on a node with one AI receipt costs 318 body parses, 42 ms | `code_schema/provenance.py` `_mapped` |
| A checklist loads every indexed node one by one, writes each as YAML and parses it again to find line numbers, twice | `studio/drafts.py` `_checked`, `link_lines` |
| A save parses the draft twice, then its answer parses it again and loads the live node | `drafts.save`, `api.draft_out` |
| Draft lists run three or four queries per draft | `api.summary_out` |
| The whole index, page bodies included, is loaded per route request, though it changes only on a rebuild (#103) | `content/reads.py` `_index` |
| Self-test and problem results are kept in module dictionaries that never shrink | `problem_file._RUNS`, `variants._RUNS`, `content/problems._VERSIONS` |
| One JavaScript bundle of 1,447 KB (424 KB compressed): every learner downloads all of Studio | `apps/web/src/App.tsx` |

Smaller, also measured: on a topic page, any re-render of the body **rebuilds all its prose and
formulas in the DOM**, because `node/prose.tsx` makes new components each time. The route map lays
itself out twice per render: 2 ms for Salmon, 19 ms for the largest test shape. Eight in-app links
are plain `<a href>`, so they reload the whole app. The route page asks `/api/routes` once per tab,
though the one Explore answer holds enough to compute them.

## 3 · Responsibilities

- **`code-schema` does eight jobs**: diagnostics for the whole project, YAML reading, blocks,
  questions and grading, images and licences, the node, editing, and AI provenance.
- **Codes point the wrong way.** `code-schema`'s `diagnostics.yml` declares the API's and the weaver's
  codes, and `code-figures` and `code-problems` hold `CS…` strings declared in a package above them.
- **`code-problems` depends on `code-figures`** mainly to borrow its JSON Schema validator.
- **`code-weaver` also holds text search**, and an exact copy of `code-schema`'s cycle finder.
- **Import cycles are hidden, not absent**: `TYPE_CHECKING` between node, exam, variants and provenance;
  28 imports inside functions, most of them between Studio and its tasks.
- **API apps depend on each other in circles**: `accounts` takes its error type from `content` and
  evidence from `learning`, which imports `accounts`; `content` and `ai` import each other.
- **HTTP and rules are mixed.** The last-operator rule is in `accounts/api.py`, request intake in
  `request_api.py`; in the other direction, `reads.py` returns HTTP statuses and AI drafting uses the
  API's response objects as its data.
- **The web's Studio folders form a cycle** (workbench, composer, drafting, drafts, problem), because
  the shared editing code (`edits`, `useDraftEdit`, `refusal`, `bench`) lives in `workbench`. So do
  `layout` and `account`, `learner` and `selftest`, and `node` and `figures`.
- **Shared words live in whichever page needed them first**: the level list is in `placement/next.ts`,
  again in `NewNodeForm` and again in `ImplementingPage`.

## 4 · Python quality

1,066 functions for 434 classes, 43 of them exceptions. Most classes are records with no methods.

| Smell | Evidence |
|---|---|
| Very long functions | `parse_blocks` 177 lines, `ai_drafting.run` 169, `parse_exam` 119, `parse_node` 118; ruff finds 36 over its complexity limit |
| Dispatch on a function's **name** | `provenance.remap` compares `function.__name__` and picks arguments by position. An edit added without a branch there is refused at run time, only on drafts with AI text |
| Modules used as objects | the figure registry does `getattr(module, "check")` on nine modules |
| Classes made of callables | problem and question kits are dataclasses holding functions |
| Untyped data | `Mapping[str, object]` then `assert isinstance`: 111 asserts; 73 uses of `Any`; provenance is a bare dict throughout |
| Data clumps | a node's files travel as up to nine loose arguments (`drafts._read`), in three places |
| Text as types | targets such as `block/3`, `exam/x`, `figure/new` are cut up by prefix in eight modules |
| Two state conventions | `Draft` and `Landing` use choices; proposals, requests, bundles, texts, imports and turns use bare strings |
| Private names used across modules | `drafts._files`, `drafts._read`, `ai_drafting._author`, `edit_inputs._block` |
| Copies | identical `block_out` (twice), `kmers_of` (twice), cycle finder (twice), `_entry_problem` (twice) |

### The web

| Smell | Evidence |
|---|---|
| Two generations of page | Requests, Skeletons, Tracks, Implementing, Assistant, AI drafting and the learner's request page hold busy and error state by hand and most write URLs inline; the others use mutations and `api/` |
| Very large components | Models 619 lines, DraftAI 600, RequestsPage 550, ExamEditor 480, ComposerPage 466, ImplementingPage 384 with 11 pieces of state in one component |
| Controls drawn by hand | segmented switch 11 times though `ai/Segmented` exists, tab bar 9, primary button 12, menu 4; 40 `<select>` and 103 inputs with at least six labelled-field components |
| One flow wired repeatedly | "refused, reload the draft" 10 times; confirm-in-place 6; a member's shown name 7 |
| Five route walks | `explore/rules`, `placement/next` (two), `route/states`, `route/layout` |
| Messages through `document` | the review page approves by a `CustomEvent` its panel listens for |
| Test helpers among product files | `examKit`, `reviewKit`, `landKit`, `fixtures`, and two fixtures of 2,700 lines in `route/` |

### The tests

They are a good safety net: 2,188 Python and 1,289 web tests, all passing on 2026-12-20, and **95%
line coverage** of packages and API. Most go through the API or the page. Four weaknesses matter
for a refactor:

- **They are weakest where the code is worst.** Lowest coverage: `tracks_api` 67%, `implementing_api`
  68%, `ai_api` 75%, `skeleton_api` 76%, `settings_api` 79%. In the web, Requests has 62 lines of tests
  for 605 of code, Tracks 47 for 288, Implementing 44 for 384.
- **No Studio endpoint has a query budget**; five learner test files do. That is how Section 2 got in.
- **Shared setup is copied**: 25 files define their own `_indexed`, 54 rebuild the index, and fixture paths are built by hand
  in 87 places. Moving a module means editing dozens of test files.
- **The Python suite takes 4 min 35 s**, and review tests fill much of its slowest list. Fixing review
  should shorten it.

## 5 · Glue: what adding one thing costs today

| To add | You edit |
|---|---|
| A block type | **20 places**: nine in `blocks.py`; `edits`, `exam`, `keys` (three), `edit_inputs`, API schemas, `block_out` twice; then `Body`, `BlockEditor`, `BlockList` and `Outline` in the web |
| An answer type | **11 Python places** (reading, writing, grading, index in and out, page, Studio in and out, review) and six in the web |
| A file in the node folder | reading, writing, drafts, the revision model, index, snapshot, provenance and landing, each with its own list of files |
| A figure kit | a Python module, a schema, two registries, two code lists, the diagnostics, then the same checks, derived values and starter again in TypeScript |
| An AI feature | its own prompt loading, message building, refusal check, queueing, state machine and stuck rule. There are eight; the queueing is copied four times and "stuck" is written four ways |
| An API error | an exception class, a branch in a ladder, an entry in a parallel tuple and the route's response map; 156 answers are built by hand |

In the web, a figure kit is listed in **nine** tables: schemas, drawings, checks, derived values,
starters, tasks, the composer's groups, its sheets and its summaries.

## One fact, many copies (second pass, 2026-12-20)

The operator's follow-up: every fact should have one source, and every thing one representation. Two
scripts looked for closed lists of values written in more than one file, and for records whose fields
are at least 60% the same.

**The same record, written again and again.** 270 record classes, 90 pairs nearly alike:

| Thing | Classes | Hand-written conversions between them |
|---|---|---|
| A question's answer | 9: the package's, two tables, three API answers, one API input, the web's | 10 functions, in `questions`, `writer`, `index`, `snapshot`, `reads` (two), Studio's `schemas` and `edit_inputs`, and the web's `exam.ts` (two) |
| A block | the package's nine classes, then nine API classes, one flat input class, the stored JSON | 12 functions in six files |
| An option, a resource, an image's credit | 5 each | a mapping each way for each |
| A node's fields | 8 | one per reader |

**The index stores a node taken apart, then puts it back together.** A question, resource, figure or
problem is never searched by its own fields; the tables are read whole, per node, in order. So 338 lines
of `index.py` exist to split a node into rows and 204 of `snapshot.py` to rebuild it.

**The same list of values, in many files** (Python, then web):

| List | Files | Already disagree? |
|---|---|---|
| Block kinds | 10 + 9 | yes: review's filter lacks three; a comment in `keys.py` lacks one |
| Answer kinds | 5 + 7 | |
| A node's fields | 11 + 1 | |
| A job's states | 9 + 3 | yes: "stuck" is written four ways |
| Evidence kinds | 1 + 4 | |
| Figure components | 1 + 5, in nine tables | |
| Draft states | 4 + 2 | yes: a submitted draft is *waiting for review* in `implementing.py` and *drafted* in `request_api.py` |
| Link kinds | 4 + 2 | |
| Levels | 1 + 3, and once in a prompt | |
| Limits | 600 minutes, 4 questions, 3 hints, 3–8 steps, 64 KB, 12 k-mers, each in both languages | yes: 480 minutes in two files; 10 characters against 8 |
| What a name may look like | 4 + 1 | |

**The API throws the lists away.** About 45 fields whose values are a closed list are typed `str`, so the
generated TypeScript is `string`, and each page writes the list again with nothing to check it.

**Codes.** 93 of 318 problem codes appear in more than one file. `CA0201`, *no such draft*, is answered
from five.

**Two languages, one rule.**

| Rule | Needed twice? |
|---|---|
| Checking and computing figures: about 900 lines of TypeScript | **No.** Learners' pages are sent computed values; only the Studio composer runs the copy |
| Checking a problem's form | No, for the same reason |
| Grading an answer | Yes: the browser grades a learner with no request, the server a reviewer. **No cases are shared, and the two disagree**: `ss` for `ß`, and an exact answer pasted with a byte-order mark, get opposite results |
| Random draws (`rng`) | Yes; no cases are shared |
| The route walk | Once in Python, five times in the web |
| Finding formulas | Yes; its cases are shared. This is the model for the two above |

**It can be one representation.** Checked with a prototype: the package's plain frozen dataclasses, each
carrying its `kind`, serve unchanged as the API's schema, the stored JSON and a tagged union in
TypeScript. A 40-block node goes to JSON and back exactly, and reads in 22 microseconds. The packages
need no new dependency.

## Defects found on the way

The first loses an author's work.

| Defect | Where | Checked by |
|---|---|---|
| **Editing a reading, tutorial or exercise erases its section** (`§17.3`): the form hides the field and sends it empty (#557) | `workbench/ResourceCard.tsx` | a test: the save sent `"part": ""` |
| The level mark draws the same bars for every level (#558) | `node/tags.tsx` | a test |
| Sign-up says "at least 10 characters"; the server accepts 8 (#559) | `account/SignUpPage`, `settings.py` | reading |
| Review's block-type filter has no image, figure or problem (#560) | `review/ReviewPage.tsx` | reading |
| Review tells reviewers "scores arrive with the judge in M5", beside the scores (#561) | `review/QueueList.tsx` | reading |
| The browser and the server grade some sequence answers differently (#563) | `node/grading.ts`, `grading.py` | running both |
| Starting from a request allows 480 minutes; everywhere else allows 600 (#562) | `implementing_api.py`, `ImplementingPage.tsx` | reading |

## 6 · What is good, and the model for the rest

Keep these as they are: `studio/follow.py` and `github.py` (a protocol, two sources, one reconciler);
`config/env.py`; the weave itself; `learning/evidence.py` (typed entries); the figure schemas as data;
the web's `learner/`, `yaml/document.ts`, `selftest/` and `placement/` logic, `route/states.ts`,
`studio/pages.ts`, `workbench/edits.ts` and `useDraftEdit`. They already show the style
the rest should have.

## 7 · Target

### Pure packages

Dependencies point down the table only.

| Package | One responsibility | Comes from |
|---|---|---|
| `code-validation` | problems, findings, code registries, YAML with lines, field checks, the JSON Schema subset | `problems`, `diagnostics`, `fields`, `records`, `yaml_lines`, `code_figures/schema` |
| `code-graph` | cycles, rings, walks over ids | both `graph.py` files |
| `code-figures` | figure kits: check, derive, tasks | itself |
| `code-problems` | problem and question kits, one base class | itself |
| `code-blocks` | block types: read, write, text, summary | `blocks`, `fences`, `math` |
| `code-questions` | answer types, try and exam questions, grading, variants | `questions`, `exam`, `grading`, `variants`, `question_rules` |
| `code-content` | a node and its parts, registries, a whole content folder | `node`, `writer`, `links`, `resources`, `images`, `figures`, `content` |
| `code-editing` | edits as commands, and provenance | `edits`, `provenance` |
| `code-weaver` | a route from a graph | `weave` |
| `code-search` | words to topics | `find` |

Each package declares its own codes. Existing codes never change.

### Django apps

| App | Responsibility |
|---|---|
| `core` | domain errors and their one handler, the acting member, rate limits, background jobs |
| `accounts`, `learning`, `health` | as now, without the circles |
| `ai` | the gateway, connections, call sites; no features |
| `catalogue` | the index and everything a learner reads |
| `drafts` | drafts, revisions, saving, checks |
| `review` | submissions, verdicts, the queue |
| `landing` | batches, GitHub, following main |
| `requests` | intake, triage, implementing, skeletons |
| `tracks` | connecting text and named tracks |
| `assist` | AI proposals, scores and the assistant |

Each app has `models`, `services` (rules; no HTTP), `api` (HTTP; no rules) and `schemas`, and other apps
use only its services.

### The interfaces that remove the glue

Superseded by the [spec](../../superpowers/specs/2026-12-20-one-representation-design.md)'s N2: the data
classes themselves are abstract and carry these methods. Kept as first drawn.

```python
class BlockType[B](ABC):
    """One per kind. Registered once; nothing else names a kind."""

    name: ClassVar[str]

    @abstractmethod
    def read(self, argument: str, inner: str, report: Report) -> B | None: ...

    @abstractmethod
    def write(self, block: B, newline: str) -> str: ...

    @abstractmethod
    def summary(self, block: B) -> str: ...


class AnswerType[A](ABC):
    kind: ClassVar[str]

    @abstractmethod
    def read(self, entry: Entry) -> A | None: ...

    @abstractmethod
    def write(self, answer: A) -> dict[str, object]: ...

    @abstractmethod
    def score(self, answer: A, given: object) -> float: ...


class NodePart[P](ABC):
    """A file or folder of a node: exam.yaml, problem.yaml, figures/, images/, provenance.json."""

    path: ClassVar[str]

    @abstractmethod
    def read(self, files: NodeFiles, report: Report) -> P: ...

    @abstractmethod
    def write(self, part: P) -> NodeFiles: ...


class Edit(ABC):
    """A change to a node that also says where each item's origin went."""

    @abstractmethod
    def apply(self, node: Node) -> Node: ...

    @abstractmethod
    def origins(self, before: Node, after: Node) -> OriginMap: ...


class DomainError(Exception):
    """Says its own code, status and sentence, so one handler answers for every route."""

    code: ClassVar[str]
    status: ClassVar[int]


class AIJob[Reply: BaseModel](ABC):
    """Queueing, claiming, calling, refusing and timing out are here, once."""

    site: ClassVar[str]
    prompt: ClassVar[str]
    reply: ClassVar[type[BaseModel]]

    @abstractmethod
    def context(self) -> dict[str, object]: ...

    @abstractmethod
    def accept(self, reply: Reply) -> None: ...
```

With them, `NodeFiles` replaces the loose arguments, `ItemRef` replaces target strings, a
`FigureKit` and a `Kit` base class replace modules and callables, and a parsed node is one value that
keeps its blocks, passed through a request instead of loaded again.

In the web: a block registry, an answer registry and one `FigureKit` record per kit in place of nine
tables; Studio loaded only when opened; queries beside their feature; one `RouteGraph` for every walk;
a `ui/` folder of controls (button, field, select, tabs, segmented, menu, confirm, refusal); and
`studio/editing/` for the code the workbench, composer and problem editor share. The browser keeps
grading and checking figures itself, as decided; schemas, starters, codes and task names are
generated from Python, so only the checks that must run in both stay written twice, held by the
shared fixture.

## 8 · Order of work

The order now lives with the decisions: the rules are in the
[spec](../../superpowers/specs/2026-12-20-one-representation-design.md) and the parts in the
[journal](../journal/).

## 9 · Index

Verdicts: **keep**; **refit**, same job but new shape; **split**, more than one job; **move**.

### `packages/code-schema`

| File | Lines | Responsibility | Verdict |
|---|---|---|---|
| `node.py` | 545 | the node; reading one; every part's file | split |
| `questions.py` | 591 | answers, options, try questions | split |
| `edits.py` | 475 | every edit | refit as commands |
| `blocks.py` | 410 | nine block kinds | refit as types |
| `exam.py` | 331 | the exam pool | refit |
| `provenance.py` | 324 | receipts, fingerprints, origin mapping | refit; type it |
| `figures.py` | 283 | figure files; a second YAML reader | refit |
| `images.py` | 265 | image records, bytes, licences | split licences out |
| `math.py` | 238 | finding and checking formulas | keep; move to blocks |
| `writer.py` | 227 | writing every part | split into the parts |
| `resources.py` | 214 | outside resources | keep |
| `graph.py` | 197 | link rules; cycle finder | split |
| `problem_file.py` | 196 | `problem.yaml`; cached self-test | refit |
| `variants.py` | 180 | questions drawn from a seed | keep; bound the cache |
| `providers.py`, `regions.py` | 287 | the two registries, read by hand | refit on `records` |
| `content.py` | 144 | a whole folder; parses `node.yaml` twice | refit |
| `figure_answers.py` | 127 | figure placement and answers | move to questions |
| `links.py` | 125 | links | keep |
| `records.py`, `fields.py`, `yaml_lines.py`, `problems.py`, `diagnostics.py`, `reference.py` | 570 | reading and reporting | move to `code-validation` |
| `question_rules.py`, `grading.py` | 176 | rules by code; scoring by kind | move onto answer types |
| `cli.py`, `advice.py`, `fences.py`, `levels.py`, `__init__.py` | 319 | small and clear | keep |

### `packages/code-figures`, `code-problems`, `code-weaver`

| File | Lines | Responsibility | Verdict |
|---|---|---|---|
| nine figure modules and `kmers.py` | 815 | one kit each | refit as `FigureKit`; typed data |
| `registry.py`, `tasks.py` | 182 | lookup by module attribute | refit |
| `schema.py`, `findings.py` | 213 | JSON Schema subset, findings | move to `code-validation` |
| `readings.py` | 36 | YAML read two ways | keep |
| `count_kmers.py`, `de_bruijn_edges.py` | 265 | problem kits | refit as classes |
| `questions/` | 396 | question kits, a second kind of kit | refit on one base |
| `self_test.py`, `kit.py`, `registry.py` | 166 | the seed test, the kit record | refit |
| `reads.py`, `rng.py` | 88 | reads, random numbers | keep; one `kmers_of` |
| `weave.py` | 123 | the route | keep |
| `graph.py` | 158 | the weaver's graph; copied cycle finder | refit |
| `find.py` | 152 | text search | move to `code-search` |
| `cli.py` | 176 | two commands | split with search |

### `apps/api`

| File | Lines | Responsibility | Verdict |
|---|---|---|---|
| `config/*` | 505 | settings from the environment | keep; tasks register themselves |
| `api.py` | 64 | 27 routers by hand | refit: each app offers its own |
| `accounts/api.py` | 290 | routes and team rules | split |
| `accounts/` others | 589 | users, invites, own account | keep; break the circles |
| `learning/*` | 260 | evidence | keep; shared limiter |
| `health/*` | 170 | checks and heartbeat | keep |
| `ai/settings_api.py` | 425 | four page features; calls models past the gateway | split |
| `ai/gateway.py` | 201 | the one door | refit: one call recorder |
| `ai/chatgpt.py`, `resolve.py` | 339 | connections, by `if kind ==` | refit as connection types |
| `ai/goals.py`, `evaluation.py` | 220 | features, not infrastructure | move |
| `ai/models.py`, `sites.py`, `schemas.py`, `secrets.py` | 292 | records | keep |
| `content/reads.py` | 518 | every learner read and its mapping | split |
| `content/index.py`, `snapshot.py` | 542 | the index in and out, by hand | refit on `NodePart` |
| `content/schemas.py`, `models.py` | 558 | answers and tables | keep; share the question columns |
| `content/` routes, `problems.py`, `numbers.py` | 413 | thin routes | keep; domain errors |
| `studio/api.py` | 1,199 | 45 routes, all error wording | split by app |
| `studio/schemas.py` | 851 | every Studio answer | split by app |
| `studio/ai_drafting.py` | 731 | proposals of three kinds | refit: a class per kind |
| `studio/landing.py` | 648 | batch, worker, poller, pull request text | split |
| `studio/review.py` | 620 | transitions, answers, queue, verdicts | split; load once |
| `studio/drafts.py` | 545 | saving and whole-graph checks | split |
| `studio/models.py` | 536 | 18 models of nine features | split |
| `studio/request_api.py`, `requests.py`, `implementing*.py`, `request_grouping.py` | 1,061 | requests; rules in routes | refit |
| `studio/skeleton*.py` | 460 | outline imports | refit on `AIJob` |
| `studio/connecting*.py`, `tracks*.py` | 668 | connecting text and tracks | refit on `AIJob` |
| `studio/assistant*.py` | 380 | the assistant | refit on `AIJob` |
| `studio/ai_*.py` others, `edit_inputs.py` | 978 | context, targets, replay, inputs | refit on `ItemRef` |
| `studio/keys.py` | 230 | review keys | refit on block types |
| `studio/github.py`, `follow.py`, `commons.py`, `log.py`, `titles.py` | 776 | outside services, the log | keep |
| `studio/tasks.py`, `kits_api.py`, `index_api.py`, `review_api.py`, `landing_api.py` | 406 | thin | keep; move with their apps |

### `apps/web/src`

Lines exclude tests, fixtures and generated types.

| Folder | Lines | Responsibility | Verdict |
|---|---|---|---|
| `learner/` | 665 | the evidence log and its sync | keep: the model for the rest |
| `api/` | 1,461 | fetchers; `queries.ts` (670) holds every feature's keys and hooks | keep the fetchers; split `queries.ts` |
| `figures/` | 4,399 | schemas, checks, drawings, answering | keep the drawings; one record per kit; generate what can be |
| `node/` | 2,986 | the topic page and every block | refit `Body`, `TryQuestion`, `TestQuestion` on registries; fix `prose.tsx` |
| `exam/` | 162 | one exam question, asked and graded | keep; move onto answer types |
| `route/` | about 1,700 | the route page, the map | keep; `layout()` is one 240-line function, split it; one walk shared |
| `explore/` | 618 | the topic list and tracks | keep; use the shared walk |
| `start/` | 378 | goals and Home | keep; links through the router |
| `placement/` | 503 | which stop to ask, the page | keep the logic; split the page |
| `selftest/` | 833 | assembling, sitting, results | keep the logic; split `TestPage` |
| `knowledge/` | 95 | what you know | keep |
| `account/` | 924 | signing in and the account page | refit: one form hook for five near-identical forms |
| `requests/` | 109 | a learner asks for a topic | refit on a mutation and shared fields |
| `layout/` | 410 | the top bar, menus, buttons | split: bar here, controls to `ui/` |
| `yaml/` | 342 | a content file edited in place | keep |
| `styles/`, `identity/`, `health/` | 428 | tokens, the specimen, health | keep |
| `studio/` root | 357 | the shell, gate, rail, `pages.ts` | keep; the search box in `StudioBar` does nothing: build or remove it |
| `studio/workbench` | 4,578 | one draft's tabs, and everyone's editing code | split: `studio/editing/`, the exam pool, the tabs |
| `studio/composer` | 2,608 | the figure composer | refit on kit records; split `ComposerPage` and `SchemaForm` |
| `studio/problem` | 1,099 | the Problem tab | keep; its form generator and the composer's become one |
| `studio/review` | 998 | the queue, the block, the verdict | refit on block types; pass callbacks, not document events |
| `studio/land` | 584 | landings and their steps | keep: the best of the Studio pages |
| `studio/drafts`, `team` | 583 | the draft list, members and invites | keep; shared fields and tables |
| `studio/drafting` | 694 | AI proposals, receipts | refit: `DraftAI` is one 600-line component for every kind |
| `studio/ai` | 936 | connections, models, usage | split `Models.tsx` (619) |
| `studio/requests`, `skeletons`, `tracks`, `implementing`, `assistant` | 1,912 | the M5 and M7 pages | refit: mutations, `api/` fetchers, shared controls, then tests |

### Tests and the rest

| Where | Lines | Verdict |
|---|---|---|
| `apps/api/tests` | 15,095 | keep; move each file with its app; one shared fixture for the index and paths |
| `tests/schema`, `weaver`, `figures`, `problems` | 8,565 | keep; move beside their packages as those split |
| `tests/guards`, `tests/repo` | 890 | keep; the guards get the new packages' allowlists |
| web tests | 16,228 | keep; helpers and fixtures into a `testing/` folder |
| `.design/build_pages.mjs` | 3,373 | one script for every board; split only if boards keep being generated |
| `ops/`, `apps/web/scripts` | 228 | keep |

## 10 · Decided

The operator agreed on 2026-12-20: the target structure, fresh migrations with a rebuilt local database,
and everything open to change before v1. The [spec](../../superpowers/specs/2026-12-20-one-representation-design.md)
records it.
