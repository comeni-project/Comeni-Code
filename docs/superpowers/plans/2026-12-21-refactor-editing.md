# The refactor, part 7: editing — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax.

**Goal:** edits become command classes sent to one endpoint, item keys become `ItemRef`s, and provenance is
typed, so nothing compares a function's name and no prefix is cut from a string.

**Architecture:** `code_schema` gains `refs.py` (`ItemRef`) and rewrites `edits.py` (`Edit` and 18 subclasses,
`Accepted`) and `provenance.py` (dataclasses, `carry_origins`). The API takes `{revision, edit}` at one route,
the edit read by its `kind`; two image routes stay. The web sends the generated `Edit` union and reads refs
through one `refs.ts`.

**Tech Stack:** Python 3.14 (frozen dataclasses, Pydantic through `code_api/codec.py`), Django Ninja,
TypeScript 7, vitest.

**Spec:** `docs/superpowers/specs/2026-12-21-refactor-editing-design.md` (E1–E7). Read it first.

## Global Constraints

- `packages/` imports no Django, HTTP client or model library (`tests/guards/purity.py`); `code_schema`
  may use `yaml`, as it does.
- **The written form of a ref does not change**: `node`, `block/3`, `try/x`, `exam/x`, `resource/2`,
  `figure/s`, `problem`. Nor does `provenance.json` (version 1), byte for byte.
- A kind is defined once: refs and edits register in `KINDS` as their class is defined, as `Block` does.
  The web takes ref kinds from generated `vocabulary.ts` and the `Edit` union from `schema.ts`.
- Refusals keep their codes: CA0203 stale, CA0013 unreadable body, CS1200–CS1203 provenance.
- No change to what a learner or author sees (spec E7).
- After any API change: `export_openapi_schema … --output apps/api/openapi.json`, then `npm run api-types`.
- Commits `refactor(…): …`, one logical change each, ending `Co-Authored-By: Claude Opus 5.5
  <noreply@anthropic.com>`. Branch `refactor/editing`.

## Review Focus

1. **A draft with AI text, edited by every kind**: receipts follow blocks through insert, move, delete,
   merged texts and removals — Task 3's parametrised test.
2. **A malformed ref from a client or a stored row** (`block/01`, `block/-1`, `exam/`, `figure`, `try/a/b`):
   one refusal, never an `IndexError` or a 500 — Tasks 1 and 4.
3. **An edit body with an unknown `kind` or an extra field**: CA0013 with a sentence — Task 4.
4. **Removing an image through the one endpoint** drops its bytes from the revision; an image still recorded
   keeps them — Task 4.
5. **Accepting a figure proposal for `figure/new`** that adds no figure, or two: refused, nothing saved —
   Task 3 (pure) and Task 4 (through the API).

---

### Task 1: `ItemRef`

**Files:**
- Create: `packages/code-schema/src/code_schema/refs.py`, `tests/fixtures/item-refs.json`,
  `tests/schema/test_refs.py`
- Modify: `packages/code-schema/src/code_schema/blocks.py` (`key` returns a ref), `code_schema/__init__.py`
  (export), `packages/code-schema/src/code_schema/provenance.py` and `apps/api/src/code_api/studio/keys.py`
  (build refs, print with `str`)

**Interfaces — Produces:**
- `class ItemRef(ABC)`, frozen slots dataclass; `KINDS: ClassVar[dict[str, type[ItemRef]]]` keyed by
  `name: ClassVar[str]` (`"node"`, `"block"`, `"try"`, `"exam"`, `"resource"`, `"figure"`, `"problem"`).
- `ItemRef.parse(text: str) -> ItemRef` raises `RefError(ValueError)` with a sentence; `__str__` writes it.
- Kinds: `NodeRef()`, `BlockRef(at: int)`, `TryRef(question: str)`, `ExamRef(question: str)`,
  `ResourceRef(at: int)`, `FigureRef(stem: str)`, `ProblemRef()`.
- `find(node: Node) -> object`: the item (a `Block`, `TryQuestion`, `ExamQuestion`, `Resource`,
  `FigureFile`, `ProblemFile`, or the node), or `RefError` naming it.
- Used by AI drafting (Task 4): `drafted(node) -> object` (what a model is shown: the item; a figure as
  its YAML loaded; a problem as `{"text": …}`; a block that is not `drafted` is a `RefError`),
  `reply(node) -> type` (the class a redraft is read as: the block's own kind, `TryQuestion`,
  `ExamQuestion`, …), `redraft(node, item) -> Edit` (Task 3's classes; `NodeRef` and `ResourceRef`
  raise `RefError`).
- `Block.key(at) -> ItemRef` (`BlockRef(at)`; `TryBlock` gives `TryRef`).

- [ ] **Step 1: write the cases** in `tests/fixtures/item-refs.json`: `{"read": [{"text", "ref": {"kind", …fields}}],
  "refused": [text…]}`. Read: every kind once, `block/0`, `block/12`, `exam/tpm-or-count`. Refused:
  `""`, `block`, `block/`, `block/01`, `block/-1`, `block/x`, `exam/`, `figure`, `try/a/b`, `stub/x`,
  `node/x`, `problem/1`.
- [ ] **Step 2: write `tests/schema/test_refs.py`**: `test_reads_each_case` (parse, compare to the
  case, `str` round-trips), `test_refuses_each_case` (`RefError`), `test_every_kind_has_a_case`
  (`set(ItemRef.KINDS) == kinds in "read"`), `test_find_names_what_is_missing` (`ExamRef("nope").find(node)`
  raises with `nope` in the sentence; `BlockRef(99)` likewise), on a fixture node from `tests/places.py`.
- [ ] **Step 3: run** `uv run pytest tests/schema/test_refs.py` → fails (no module).
- [ ] **Step 4: implement `refs.py`**, and `Block.key`/`TryBlock.key` returning refs. Callers
  (`provenance.items`, `keys.review_keys`, `remap`) wrap with `str(...)` for now; Task 2 stops that in
  provenance.
- [ ] **Step 5: run** `uv run pytest tests/schema apps/api/tests/test_review_keys.py && uv run mypy` → pass.
- [ ] **Step 6: commit** `refactor(schema): an item of a node is an ItemRef, parsed and written in one place`.

### Task 2: typed provenance

**Files:**
- Modify: `packages/code-schema/src/code_schema/provenance.py`, `node.py` (`provenance: Provenance | None`),
  `apps/api/src/code_api/studio/ai_origins.py` (`snapshot`), every reader of `node.provenance[...]`
  (`grep -rn "provenance\[" apps/api/src`)
- Test: `tests/schema/test_provenance.py`, `tests/schema/test_provenance_budget.py` (new)

**Interfaces — Produces:**
- `Source(hash: str, title: str | None, url: str | None, licence: str | None)`,
  `Receipt(model: str, prompt_id: str, settings: Mapping[str, int | float | str | None], sources: tuple[Source, ...])`
  — `settings` stays a mapping, since an absent key and `null` differ in the file,
  `Binding(fingerprint: str, receipts: tuple[str, ...], baseline: str | None)`,
  `Provenance(receipts: Mapping[str, Receipt], items: Mapping[str, Binding])` with
  `binding(ref: ItemRef) -> Binding | None`. All frozen dataclasses. `Source` writes only the keys it holds.
- `items(node) -> dict[ItemRef, object]`; `fingerprints(node) -> dict[ItemRef, str]`.
- `read_provenance(text, node, *, file) -> tuple[Provenance | None, list[Problem]]` (same checks and codes),
  `write_provenance(p: Provenance) -> str` (same bytes as today's for the same value).
- `attach(node, ref: ItemRef, identity: str, receipt: Receipt) -> Node`.
- `carry_origins(before: Node, after: Node, labels: Labels) -> Node` replaces `_mapped`'s caller side; it
  takes `items(after)` **once**. `Labels = list[tuple[Block, list[ItemRef]]]`, the before-blocks with their
  labels, as `remap` builds `tagged` today. (Task 3 moves the per-edit branches out of `remap`.)

- [ ] **Step 1: tests**: `test_reads_and_writes_byte_for_byte` (every `provenance.json` under
  `tests/fixtures/` and the ones `test_provenance.py` builds: read, write, equal text), existing CS1200–1203
  cases still pass, `test_binding_by_ref`. Budget: `test_one_field_set_parses_the_body_at_most_once` —
  patch `code_schema.body.parse_blocks` with a counter, run `set_fields` (Task 3: `SetFields`) on a node
  with one receipt, assert `≤ 1` (today 318).
- [ ] **Step 2: run** → budget fails, typed tests fail.
- [ ] **Step 3: implement**; the API's `provenance` field stays the same JSON (`codec.as_json` of the
  dataclass gives `{"receipts", "items", "version"}`: check `Provenance` writes `version: 1`).
- [ ] **Step 4: run** `uv run pytest tests/schema apps/api/tests -k "provenance or origin or ai" && uv run mypy` → pass;
  then `npm test` in `apps/web` (it reads `provenance.items[key]`) → pass, unchanged.
- [ ] **Step 5: commit** `refactor(schema): provenance is typed, and fingerprints are taken once per edit`.

### Task 3: edits as commands

**Files:**
- Rewrite: `packages/code-schema/src/code_schema/edits.py`
- Modify: `provenance.py` (drop `tracked`, `remap`'s branches), `node.py` (drop `origin_mapped`),
  `apps/api/src/code_api/codec.py` (drop `exclude={"origin_mapped"}`)
- Test: every file under `tests/schema/` that imports `code_schema.edits` (7 files: rewrite calls as
  commands, `insert_block(node, 0, b, q)` → `InsertBlock(at=0, block=b, question=q).run(node)`),
  `tests/schema/test_edit_kinds.py` (new)

**Interfaces — Produces:**
- `class Edit(ABC)`, frozen slots kw_only; `KINDS: ClassVar[dict[str, type[Edit]]]`; `kind: str`;
  abstract `apply(node) -> Node`, abstract `describe() -> str`; `relabel(labels: Labels, before: Node,
  after: Node) -> Labels` (default: unchanged); `run(node) -> Node` — not overridden by any subclass:
  `after = without_unplaced_figures(self.apply(node))`, then `carry_origins(node, after,
  self.relabel(...))` when `node.provenance` is not None.
- `AnyEdit`: the union of the kinds, built as `AnyBlock` is.
- The 18 kinds, `kind` in kebab case, fields as today's function arguments:
  `SetFields(title, claim, region, level, minutes)` (all optional) `set-fields`;
  `SetLinks(link_kind: LinkKind, links)` `set-links`; `SetResources(resources)`;
  `InsertBlock(at, block: AnyBlock, question: TryQuestion | None)`; `UpdateBlock(at, block, question)`;
  `MoveBlock(at, to)`; `DeleteBlock(at)`; `AddExamQuestion(question)`;
  `UpdateExamQuestion(question_id, question)`; `DeleteExamQuestion(question_id)`;
  `AddFigure(at, question, caption, component, alt, text)`; `SetFigure(stem, text)`; `RemoveFigure(stem)`;
  `SetProblem(text)`; `RemoveProblem()`; `AddImage(at, record: ImageRecord, caption)` (record, then its
  block: today's `insert_block(set_image_record(...))`); `SetImageRecord(record)`; `RemoveImage(file)`.
- `describe()` gives today's change lines, read off `studio/api.py` (`"deleted block 3"`,
  `"set title, claim"`, `"replaced the needs links"`, `"added a table figure"`, …).
- `relabel` overrides: `InsertBlock`, `DeleteBlock`, `UpdateBlock`, `MoveBlock`, `RemoveImage`,
  `RemoveFigure`, `RemoveProblem`, `AddFigure` (when placed), `AddImage`, `SetProblem` (when the node had
  none), and `UpdateExamQuestion` (its rename — give `Labels` room for it, or let `carry_origins` take a
  `renamed: Mapping[ItemRef, ItemRef]`; builder's choice, one way only).
- `Accepted(edit: Edit, identity: str, receipt: Receipt, ref: ItemRef | None, component: str | None)`,
  not in `AnyEdit` (no `kind` in `KINDS`): `apply` is `attach(self.edit.run(node), ref, …)`; `ref=None`
  means the one figure the edit added (else `EditError("Save must add exactly this figure.")`);
  `component`, when given, must be that figure's (else `EditError("The chosen figure component changed.")`).
  `describe()` is `f"kept AI proposal {identity}"`.
- Gone: `tracked`, `remap`, `Node.origin_mapped`, the function names.

- [ ] **Step 1: `test_edit_kinds.py`**: `test_every_kind_carries_origins` — parametrised over
  `Edit.KINDS`, one instance each from a table `EXAMPLES: dict[str, Callable[[Node], Edit]]` (the test fails
  if a kind has no example), each run on a fixture node with a receipt on every item: assert
  `read_provenance(write_provenance(after.provenance), after)` has no problems, and that an untouched item
  keeps its receipt. `test_every_kind_round_trips` — `codec`-free: `Edit.KINDS[e.kind]` is `type(e)`, and
  `e.describe()` is non-empty. `test_receipts_follow_a_move` (move block 1 to 3: the receipt is on
  `block/3`), `test_merged_texts_keep_both_receipts` (delete the block between two texts).
  `test_accepted_new_figure_needs_exactly_one` (an `AddFigure` adding one: bound to `figure/<stem>`; a
  `SetFields` wrapped with `ref=None`: `EditError`).
- [ ] **Step 2: run** → fails (no classes).
- [ ] **Step 3: implement**; move each function's body into its `apply`, each `remap` branch into its
  `relabel`. The private helpers (`faithful`, `_stems_without`, `_answered_by`, …) stay functions.
- [ ] **Step 4: rewrite the 7 schema test files** to commands; behaviour assertions do not change.
- [ ] **Step 5: run** `uv run pytest tests/schema && uv run mypy packages tests/schema` → pass.
  `apps/api` breaks here and Task 4 mends it, so **Tasks 3 and 4 are one commit**: no commit leaves a suite red.
- [ ] **Step 6: no commit yet**; go on to Task 4.

### Task 4: one endpoint

**Files:**
- Modify: `apps/api/src/code_api/studio/api.py` (the edit section), `drafts.py` (`Edit` is the class;
  `save` drops unrecorded images), `ai_edits.py`, `ai_context.py`, `ai_drafting.py`, `assistant_chat.py`,
  `reading.py`, `codec.py` (an `ItemRefText` annotated type: a `str` in the schema, `ItemRef.parse` on
  read, `str` on write), `apps/api/openapi.json`
- Delete: `apps/api/src/code_api/studio/edit_inputs.py`, `ai_origins.require_mapping`
- Test: `apps/api/tests/test_draft_edits.py` and the 7 other files that post to edit routes (paths →
  `edits`), `apps/api/tests/test_edit_endpoint.py` (new); the API tests importing `code_schema.edits`
  (commands)

**Interfaces:**
- Consumes: `Edit`, `AnyEdit`, `Accepted` (Task 3); `ItemRef` (Task 1).
- Produces: `POST /api/studio/drafts/{public_id}/edits`, body `EditIn(revision: int, edit: AnyEdit,
  proposal: FigureAssociationIn | None = None)` → `SavedOut`; responses `_EDIT_RESPONSES`.
  `drafts.save(draft, *, based_on, edit: Edit, by, images=None) -> Saved` — the change line is
  `edit.describe()`, so `change=` goes.
- Kept routes: `POST …/images` (multipart: `upload` file, `edit` a JSON field holding an `AddImage`; the
  server frees the name before building it) and `POST …/images/commons` (fetches, then builds `AddImage`).
  Gone: `POST …/images/{file}/file`, and every other edit route.

- [ ] **Step 1: `test_edit_endpoint.py`**: `test_each_kind_saves` (parametrised over the kinds the web
  sends — all but `AddImage` — one revision each, change line from `describe`);
  `test_unknown_kind_is_ca0013`, `test_extra_field_is_ca0013`; `test_stale_is_ca0203`;
  `test_removing_an_image_drops_its_bytes` and `test_a_recorded_image_keeps_its_bytes`;
  `test_figure_proposal_adding_two_figures_is_refused` (nothing saved);
  `test_a_malformed_target_is_one_refusal` (`block/01` to the AI draft route: 422 with its code, not 500).
- [ ] **Step 2: run** → fails.
- [ ] **Step 3: implement.** `ai_edits.payload(node, ref)` is `as_json(ref.drafted(node))` and
  `apply_candidate(node, ref, value)` reads `value` as `ref.reply(node)` (closed) and runs
  `ref.redraft(node, item)`, the checks that stay (*keeps its id*, *keeps how a question varies*, *keeps its
  kit*, *keeps its component*) moving into the ref's `redraft`. `RefError` becomes `WrongTarget` once, where
  a target is read. `ai_context` takes the schema from `TypeAdapter(ref.reply(node))`. `ai_drafting.accept`
  and `save_figure` build `Accepted(...)`; resource candidates use `ResourceRef(len(node.resources))`.
- [ ] **Step 4: move the API tests** to the endpoint and to commands.
- [ ] **Step 5: run** `uv run pytest apps/api && uv run mypy && uv run ruff check . && uv run ruff format --check .`
  → pass; export `openapi.json` and confirm the edit routes are gone from it.
- [ ] **Step 6: commit** Tasks 3 and 4 together: `refactor: an edit is a command, sent to one endpoint`.

### Task 5: request and skeleton targets

**Files:**
- Modify: `apps/api/src/code_api/studio/skeletons.py` (`node/`, `stub/`, `need/`), `requests.py` /
  `request_api.py` (`node/`, `request/`); a small `targets.py` beside them in `studio/`
- Test: the existing skeleton and request tests, plus `apps/api/tests/test_targets.py`

**Interfaces — Produces:** `MergeTarget` (`NodeTarget(node_id)`, `RequestTarget(public_id)`) and
`ScoreKey` (`StubKey(stub)`, `NeedKey(stub, need)`), each with `parse(text)` and `__str__`, the written
forms as today. Their kinds reach `vocabulary.ts` as `ItemRef`'s do (Task 6).

- [ ] **Step 1: tests**: round trips and refusals for each, as Task 1's cases (inline, Python only; the web
  reads them through Task 6's parser, so add their cases to a second fixture `tests/fixtures/targets.json`).
- [ ] **Step 2: run** → fails. **Step 3: implement**, replacing `target[5:]` and each `startswith`.
- [ ] **Step 4: run** `uv run pytest apps/api -k "skeleton or request"` → pass.
- [ ] **Step 5: commit** `refactor(studio): a request's target and a skeleton's score key are classes`.

### Task 6: the web

**Files:**
- Create: `apps/web/src/studio/refs.ts`, `apps/web/src/studio/refs.test.ts`
- Modify: `apps/api/src/code_api/vocabulary.py` (export `ITEM_REFS`, `MERGE_TARGETS`, `SCORE_KEYS`: kind →
  its fields), `apps/web/scripts/generate-api-types.ts` if it needs to learn them,
  `apps/web/src/api/vocabulary.ts` (generated), `studio/workbench/edits.ts`, `useDraftEdit.ts`,
  `Requests.tsx`, `BlockList.tsx`, `ResourcesTab.tsx`, `ExamEditor.tsx`, `ExamPoolTab.tsx`,
  `drafting/DraftAI.tsx`, `composer/ComposerPage.tsx`, `requests/RequestsPage.tsx`,
  `requests/ProposalDetails.tsx`, `review/reviewKit.tsx`; the 13 test files that mock edit paths
- Test: `refs.test.ts` runs `tests/fixtures/item-refs.json` and `targets.json`

**Interfaces — Produces:** `type ItemRef` (a tagged union by `kind`, fields as Python's), `refText(ref):
string`, `readRef(text): ItemRef | null`, and `blockRef(at)`, `tryRef(id)`, `examRef(id)`,
`resourceRef(at)`, `figureRef(stem)`; the same pair for merge targets and score keys. `edits.ts`'s
constructors return `Edit` from `schema.ts`; `sendEdit(id, revision, edit)` posts `{revision, edit,
proposal?}` to `…/edits`; an image upload sends `edit` as a JSON string field.

- [ ] **Step 1: `refs.test.ts`**: every case of both fixtures reads and writes back; every refused text is
  `null`. Run → fails.
- [ ] **Step 2: implement `refs.ts`**, then replace each `startsWith`/`slice` and each hand-built
  `` `block/${at}` `` with it.
- [ ] **Step 3: `edits.ts`**: constructors build the union; `edits.test.tsx` asserts the posted body for one
  kind of each shape, and the upload's form field.
- [ ] **Step 4: move the 13 test files' mocks** to `…/edits`.
- [ ] **Step 5: run** in `apps/web`: `npm run lint && npm run typecheck && npm test && npm run build` → pass.
- [ ] **Step 6: commit** `refactor(web): edits are the API's commands, and refs are read in one place`.

### Task 7: the guard, and the record

**Files:**
- Create: `tests/guards/test_no_cut_keys.py`
- Modify: `CLAUDE.md` (Layout: `refs.py`, `edits.py` as commands, `targets.py`), a new journal entry
  `docs/notes/journal/2026-12-21-refactor-part-7.md`; move the spec and this plan to `archive/` when merged

- [ ] **Step 1: write the guard**: scans `packages/*/src`, `apps/api/src` and `apps/web/src` (tests and
  generated files excepted) for a ref or target prefix (`block/`, `try/`, `exam/`, `resource/`, `figure/`,
  `node/`, `request/`, `stub/`, `need/`) inside `startswith`/`startsWith`, `removeprefix`, a slice after
  one, or a template or f-string building one; and for `__name__` compared or passed as an argument.
  Allowed only in `refs.py`, `targets.py` and `refs.ts`.
- [ ] **Step 2: watch it fail** on the tree before this part: `git worktree add ../part7-before
  f6ffb21`, run the guard with its root pointed there → it lists `ai_edits.py`, `provenance.py`,
  `Requests.tsx`, …; then remove the worktree.
- [ ] **Step 3: run it here** → passes. Run everything CI runs (`CLAUDE.md`'s command lists, and
  `ops/stack-check.sh` against a Compose stack).
- [ ] **Step 4: journal entry and `CLAUDE.md`**; `tests/repo/test_doc_sizes.py` passes.
- [ ] **Step 5: commit** `test(guards): no item key is cut or built outside its class` and
  `docs: part 7, editing`.
