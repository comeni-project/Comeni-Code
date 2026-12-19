# M8.6 Seeded Variants — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task (`CLAUDE.md`: drive the work yourself, subagents only for review). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An exam question is written once and drawn with new values from a seed, its answer computed and checked over 20 seeds.

**Architecture:** A question kit in `code-problems` draws values, an answer and figures from a seed. In
`code-schema` a varied question's answer is one more `Answer`, `Varied`, so every path that carries a
question carries it; `draw()` turns it into an ordinary question. The server draws; the browser
asks and grades as now.

**Tech Stack:** Python (pure packages), Django + Ninja, React. No new dependency.

**Spec:** `docs/superpowers/specs/2026-12-18-m8-6-seeded-variants-design.md` (V1–V6).

## Global Constraints

- Kits live in `code-problems`, use only its `Rng`, and import from `code_figures` only what
  `tests/guards/purity.py` allows; adding `code_figures.graph_artifacts` there is part of Task 1.
- Nothing in a file is evaluated. `{{name}}` is replaced only in the stem and the rationale, only in a
  question with `variants`, and only for a name the kit declares. `{{answer}}` is refused in a stem.
- With `variants`: no `answer`, `options`, `unit`, `tolerance`, `accept`, `exact` or `steps`.
- Kits: `kmer-count` (number), `kmer-walk` (sequence), `graph-artifact` (choice).
- Seeds 0–19 at validation; exactly one right option, worked out again; no two options alike; at least
  12 of 20 differ. Seeds are digits below 2**64; a bad one is CA0011 (422).
- New codes: CS0826 (variants unreadable, unknown kit, wrong kind, or an answer beside them), CS0827 (a
  slot), CS0828 (params), CS0829 (a seed fails), CS0830 (too alike).
- A question without `variants` reads, writes, stores and answers byte for byte as before.
- After an API change: export `openapi.json`, then `npm run api-types`.

## Review Focus

1. **A pool read by a draft whose kit changed or is gone**: the index still reads, and the pool still
   answers without that question. Test in Task 3.
2. **TeX in a varied stem** (`$G_{k}$`) is left alone; `{{k}}` inside it is replaced. Test in Task 2.
3. **The same placement reloaded or refetched** must not change a question under the learner: the seed
   holds for the sitting. Test in Task 3.
4. **A drawn figure's alt text** must describe the graph without naming the answer. Test in Task 1.
5. **Switching a saved question to varied and back** keeps the words and loses no save. Test in Task 5.

---

### Task 1: Question kits

**Files:**
- Create: `packages/code-problems/src/code_problems/questions/{__init__,kit,kmer_count,kmer_walk,graph_artifact,self_test}.py`,
  `packages/code-problems/src/code_problems/schemas/{kmer-count,kmer-walk,graph-artifact}.json`
- Modify: `code_problems/rng.py`, `code_problems/__init__.py`, `tests/guards/purity.py`
- Test: `tests/problems/test_question_kits.py`

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True)
class DrawnFigure: component: str; alt: str; data: Mapping[str, object]
@dataclass(frozen=True)
class DrawnOption: right: bool; text: str = ""; figure: DrawnFigure | None = None
@dataclass(frozen=True)
class Draw:
    values: Mapping[str, str]                 # the slots, without `answer`
    answer: int | str | tuple[DrawnOption, ...]
@dataclass(frozen=True)
class QuestionKit:
    name: str; kind: str; about: str; slots: tuple[str, ...]
    schema: Mapping[str, object]; example: Mapping[str, object]
    rules: Callable[[Params], list[tuple[str, str]]]
    draw: Callable[[Params, Rng], Draw]
    proves: Callable[[Params, Draw], str | None]   # why the answer is wrong, worked out again
QUESTION_KITS: Mapping[str, QuestionKit]
def named(seed: int, name: str) -> Rng             # rng.py
def question_self_test(kit: QuestionKit, params: Params, name: str) -> list[Finding]
def params_findings(kit: QuestionKit, params: Params) -> list[Finding]
```

- [ ] Tests first: the same seed draws the same question and two names differ; `kmer-count`'s answer equals
  a count by slicing; `kmer-walk`'s answer holds exactly the walk's k-mers in order, none twice;
  `graph-artifact` draws four options of which one is the kind asked, for each of `bubble`, `tip`,
  `clean`, `repeat`, over 50 seeds; its alts name no kind; the self-test passes each example, and fails a
  kit with a wrong answer, one with two right options, one with two options alike, one that raises, and one that
  always draws the same.
- [ ] Run, fail, implement, run `uv run pytest tests/problems tests/guards -q` and `uv run mypy`. Commit.

### Task 2: The format

**Files:**
- Create: `packages/code-schema/src/code_schema/variants.py`, `tests/schema/test_variants.py`
- Modify: `code_schema/{questions,exam,writer,question_rules,diagnostics.yml,__init__}.py`,
  `docs/reference/diagnostics.md`, `tests/fixtures/salmon/algorithms/de-bruijn-graphs/` (`exam.yaml`; its
  four `options-*` figures go), the tests that pin those figures

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True)
class Varied: kind: str; kit: str; params: Mapping[str, object]      # in the Answer union
@dataclass(frozen=True)
class Drawn: question: ExamQuestion; figures: tuple[FigureFile, ...]
def draw(question: ExamQuestion, seed: int) -> Drawn   # an unvaried question comes back as it is
```

- A drawn figure's stem is `<question id>--<n>`, which no file can have (`STEM` takes no double hyphen).
- [ ] Tests first: reads and writes back byte for byte; each refusal by code and line; slots replaced in
  stem and rationale; Review Focus 2; `draw` gives a number, a sequence, and a choice with four figures that
  `figure_findings` accepts; CS0829 names its seed; the de Bruijn fixture validates clean with three varied
  questions (the *done when*).
- [ ] Run, fail, implement, regenerate the reference, run `uv run pytest tests -q` and `uv run mypy`. Commit.

### Task 3: The index, the pool and placement

**Files:**
- Modify: `content/{models,index,snapshot,reads,api}.py`, a new migration `0017`, `openapi.json`,
  `apps/web/src/api/{nodes,queries,schema}.ts`, `apps/web/src/placement/PlacementPage.tsx`
- Test: `test_exam_pool_api.py`, `test_content_index.py`, `test_snapshot.py`, `PlacementPage.test.tsx`

**Interfaces:**
- `ExamQuestion.variants`: a nullable `TextField` of JSON, since jsonb reorders keys.
- `GET /api/nodes/{id}/exam?seed=`; no seed is 0. `useExam(id, seed)`, `examUrl` carries `seed`.
- [ ] Tests first: the same seed twice, two seeds, no seed, a bad seed; drawn figures come with the pool; Review
  Focus 1 (the kit removed from the registry: logged, question left out); the snapshot equals the folder's
  node; `/api/routes`' count unchanged; Review Focus 3.
- [ ] Run, fail, implement, run. Commit.

### Task 4: Studio's API

**Files:**
- Modify: `studio/{edit_inputs,schemas,api,review,kits_api,ai_edits,ai_context}.py`
- Test: `apps/api/tests/test_exam_variants_api.py`

**Interfaces:**
- `VariantsIn/Out { kit: str; params: dict }` on `ExamQuestionIn` and `StudioExamQuestionOut` (null when none).
- `GET /api/studio/question-kits` → `[{ name, kind, about, slots, params_schema, example }]`.
- `GET /api/studio/drafts/{id}/exam/{question_id}/drawn?seed=` → `ExamPoolOut` of that one question.
- A reviewer answers the drawing at seed 0, graded as any question.
- [ ] Tests first: save, re-read, drawn at two seeds; params refused with their code; a review answered right and
  wrong; an AI candidate that changes the kit or params is refused (CA0500). Run, fail, implement, run. Commit.

### Task 5: Studio's screens

**Files:**
- Create: `studio/workbench/VariantsEditor.tsx`, `studio/workbench/DrawnQuestion.tsx`
- Modify: `ExamEditor.tsx`, `ExamSidePanel.tsx`, `exam.ts`, `review/ReviewQuestion.tsx`, `api/kits.ts`, `api/queries.ts`
- [ ] Tests first: *Vary this question* offers the kits and fills the example's params; the answer fields give
  way, the slots are listed; the preview of a saved varied question is the server's, and *Show another* asks for
  the next seed; Review shows the drawing, the answer, then *Show another*; Review Focus 5. Run, fail, implement,
  run `npm test`, lint, typecheck, build. Commit.

### Task 6: Walk it, and close the part

- [ ] CI's commands with CI's `env:`; a browser walk (placement on *de Bruijn graphs* twice, the builder, the
  preview); a fresh review of the branch, its findings fixed test-first; the journal entry; push and open the PR
  (`Closes #529`).
