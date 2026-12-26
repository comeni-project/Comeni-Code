# The refactor, part 8: kits

**Status: agreed with the operator, 2026-12-22**, after a builder's read. Part 8 of [one representation](2026-12-20-one-representation-design.md)
(N2, N5); the parts list is in the journal (2026-12-20). It builds on part 7's one endpoint. Sections are K.

**Done when** a kit is one Python class and one React record, and no figure check or derivation is written in
TypeScript.

## K1 · What is wrong today

- **A figure kit is a module** that `code_figures/registry.py` reads with `getattr(module, "check")`, `derive`,
  `STARTER` and `TASKS`, nine of them (`kmers.py` holds what the k-mer kits share), beside a `CODES` set written by
  hand. A **problem kit** is a dataclass of nine
  callables (`code_problems/kit.py`); the question kits (`questions/kit.py`) are the same shape.
- **The browser runs a second copy** so the composer can refuse what the server would: `figures/validate.ts` (the JSON
  Schema subset), `kits.ts` (each kit's checks, starters, derive, and 25 codes by hand), `read.ts` (the file's YAML),
  the derivations in `figures/domain/*.ts`, and the generated `schemas.ts` (1,146 lines). About 1,500 lines, held to
  Python by `tests/fixtures/figures/cases.json`. The problem tab validates params with the same `validate.ts`.
- **The learner's page re-validates every figure** (`Figure.drawable`), though the server sends only figures that read.

N5 decided that checking and computing figures and problems leaves the browser (operator, 2026-12-20).

## K2 · What others do

From [the study](../../notes/research/2026-12-22-cms-patterns.md), which also says what parts 9–11 take.


- **Wagtail's live preview** posts the whole edit form, debounced (`WAGTAIL_AUTO_UPDATE_PREVIEW_INTERVAL`, 500 ms by
  default, and only while the preview or checks panel is open). The server runs the save's own form validation with
  required fields deferred, commits nothing, and answers `{is_valid, is_available}`; while the form is invalid the
  panel keeps the last valid preview. A block's `clean()` is the one validation, for a save and a preview alike.
  ([preview view](https://raw.githubusercontent.com/wagtail/wagtail/main/wagtail/admin/views/generic/preview.py),
  [PreviewController](https://raw.githubusercontent.com/wagtail/wagtail/main/client/src/controllers/PreviewController.ts),
  [StreamField validation](https://docs.wagtail.org/en/latest/advanced_topics/streamfield_validation.html))
- **Payload** validates and renders form state on its server (`form-state`), re-rendering only the fields that changed
  ([commit e87521a](https://github.com/payloadcms/payload/commit/e87521a)); its client-side live preview only merges
  form state for drawing ([docs](https://payloadcms.com/docs/v3/live-preview/client.md)).

Taken from them: **the save's validation is the check**, debounced at 500 ms, and **the last good drawing stays** while
the working copy is refused. Not taken: storing a preview state (Wagtail's `FormState` row), since the composer draws
in React from the answer itself.

## K3 · A figure kit is one class

`code_figures/kit.py`:

```python
class FigureKit(ABC):
    KITS: ClassVar[dict[str, FigureKit]] = {}  # filled as each kit is defined, by name
    name: ClassVar[str]
    codes: ClassVar[frozenset[str]]  # the codes its checks may give
    starter: ClassVar[Mapping[str, object]]
    tasks: ClassVar[Mapping[str, Task]] = {}

    @cached_property
    def schema(self) -> Schema: ...  # schemas/<name>.json, read once

    def check(self, data: Data) -> list[Finding]:
        return []

    def derive(self, data: Data) -> dict[str, object]:
        return {}
```

- Each module defines one subclass and an instance; defining it registers it. `registry.py` keeps
  `figure_findings` and `derived` over `FigureKit.KITS`; `COMPONENTS`, the `getattr`s and the `CODES` set go.
  `CODES` becomes the union of each kit's `codes` and the shared ones: `findings.py`'s (UNKNOWN, NOT_ALLOWED, WRONG,
  BOUND), `tasks.py`'s NO_TASK and `kmers.py`'s SHORT and TOO_MANY, each declared once where it is raised.
- **A figure's problems name their field**: `code_schema/figures.py` gives each `Problem` the finding's path as
  `field`, as problem files do, instead of folding it into the message; the composer's cells, Go-to, Sheet and
  SchemaForm keep pointing at the cell. *(Builder's call.)*
- Tasks stay `Task` objects (`tasks.py`), held by their kit.
- **The JSON Schema files stay** (`schemas/<name>.json`): they are data, read once, and served (K5).

## K4 · A problem kit is one class

`code_problems/kit.py`: `Kit` becomes an abstract class with `name`, `rung`, `schema`, `max_bytes`, `about`, `says`
and `example` as class attributes and `rules`, `cost`, `generate`, `solve`, `check` as methods; a mistake is a method
named in `mistakes: ClassVar[Mapping[str, str]]` (the mistake's name to its method's), so the 20-seed self-test still
makes each on purpose. Registered as defined. `questions/kit.py` (the exam question kits, M8.6) takes the same shape.
`Dataset`, `Case` and `Verdict` stay dataclasses.

## K5 · The server checks; the composer asks

- **A dry run.** `EditIn` gains `dry_run: bool = False`. With it, `drafts.save` does everything a save does (the lock,
  the stale check, the edit, the files read back) and stores no revision. A dry run of an AI figure proposal checks
  it and consumes nothing.
- **It answers a check, not a refusal**: 200 with `CheckedOut {saves: bool, problems, warnings, figure?, problem?}`.
  `saves` and `problems` are exactly what the save would say (it would refuse when `saves` is false); `figure` is the
  edit's figure as read, with `derived`, **whenever its data reads**, even when the file is refused for something
  else (no alt text yet, a source); `problem` is the problem as read, with its sample. So an interactive figure still
  draws its task before its alt text is written, as today, and the answer is one figure, not a whole draft.
  A stale revision is still 409 CA0203. *(Builder's call, after Wagtail's `is_valid` beside the last good preview.)*
- **Figure kits are served** like problem kits: `GET /api/studio/figure-kits` → each kit's name, data schema, starter
  and the starter's `derived` (Choose draws its thumbnails from it), and its tasks (name, fields schema). The
  composer's Choose step, SchemaForm and Interaction read them, loaded with the composer.
- **The composer** sends its working copy as the edit it would save (`add-figure` or `set-figure`) with
  `dry_run`, 500 ms after typing stops, one request in flight at a time (a newer copy waits, then replaces the
  queued one). It draws the figure and its Computed block from the answer. **While a copy is refused it keeps the last
  good drawing**, marked as the last that read, and lists the refusal's problems where `ChecksList` lists them now.
- **The problem tab** checks its text the same way, with `set-problem`. A problem's dry run runs its 20-seed
  self-test, so it has its own budget (K7); the 500 ms pause and one request in flight bound how often.
- `summary.ts`'s words for what a kit computed stay in the web, read from `derived` (they are wording, not a rule).

*Rejected:* **a check endpoint per kind** (`/figures/check`, `/problems/check`): a second path that can drift from what
a save refuses, and the problem check still needs the draft's callouts. **Keeping the browser's checks for instant
feedback**: the copies are the largest the audit found, and the only reader is an author, who waits 500 ms.

## K6 · One React record per kit

`figures/kits.tsx`: `FIGURE_KITS: Record<Component, FigureKitView>`, and a view is `{ draw, says?, sheets? }`: how the page draws it (today's
`registry.ts` renderers), the Computed block's words (today's `summary.ts`), and how its data is edited as sheets
(today's `sheets.ts` entries). A kit left out does not compile. The learner's bundle imports only `draw`; Studio's
pieces stay in Studio's bundle.

**Types stay generated.** `npm run figure-types` keeps writing `figures/schemas.ts` from the JSON Schema files and
`readings.json`, but only types and data: the `Component` union, each kit's data type (`ChartData`, `FigureData`, …),
and `TWO_READINGS` and `CHARACTERS`, which the YAML writer uses for every file. The `SCHEMAS` constant leaves it;
forms read the served schemas. `Schema` and `Finding` become types in it. A generated type is not a copy of a rule.
*(Builder's call: the OpenAPI document types `FigureOut.component` as a string, and embedding each kit's schema with
its `$defs` would not survive the generator.)*

**What goes** from the web: `figures/validate.ts`, `kits.ts`, `read.ts`, `schemas.ts`'s `SCHEMAS`, the derivations in `figures/domain/` (`kmerGraph.ts`, `graphArtifacts.ts`, `readTiling.ts`,
`kmerWindow.ts`, `compareGraphs.ts`) and `cases.test.ts`. **What stays**: `domain/kmers.ts`'s `spells`, which grades a
figure answer in the learner's browser (N5, *grading an answer*), and the figures' drawing code. `Figure.drawable`
stops validating; a component the page does not know still draws the alt text.

`tests/fixtures/figures/cases.json` stays as Python's cases.

## K7 · Tests and budgets

- Every figure kit and every problem kit is registered and has every member (a test over `KITS`).
- A dry run stores nothing and answers what the save would, for an accepted and a refused copy of each kind.
- The composer: typing a burst sends one dry run after 500 ms; a refused copy keeps the last good drawing and shows the
  problems; one request is in flight at a time.
- Budgets (`test_studio_budgets.py`): a dry run of `set-figure` on de-bruijn-graphs, and of `set-problem` with its
  self-test, each inside the save's.
- The one-home guard learns the figure codes; the part 7 guard is unchanged.

## K8 · Not in this part

No change to what a learner sees. No new component, task or problem kit. Jobs (part 9), the Studio split (part 10)
and the web's shared controls (part 11) are later parts.
