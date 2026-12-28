# Answer kinds end to end, and code-schema's layers (the second audit's part 2)

**Status: agreed with the operator, 2026-12-27** ("go ahead, you can spec plan and implement"; the order and #596 decided
2026-12-26). Part 2 of #597. The audit: `docs/notes/research/2026-12-26-code-audit-2.md`.

## Why

Adding an answer kind is the costliest row left: three Python places plus three more for a kind that needs its
question's figure, a review view that reshapes each kind by hand, and about nine web places, mostly unchecked. The
audit also found `code-schema`'s modules in one import loop of eight, held apart by `TYPE_CHECKING`. #596 chose a
layer guard over a ten-package split, built here.

**Done when** an answer kind is one Python class (its reading, writing, scoring, rules, placement, drawing and hiding)
and one entry in each of the web's answer tables, every table typed `{ [K in Kind]: … }` so a kind left out does not
compile; no caller outside `answers.py` asks an answer's class or kind; `code-schema`'s modules import downward
through one list of layers, with no loop and no `TYPE_CHECKING` import between them.

## K1 · An answer holds what its kind decides

Each `Answer` subclass gains, beside `read`, `written` and `score`:

- **`rules: ClassVar[tuple[Rule, ...]]`**, the builder's checks for its kind (M4P.4). `question_rules.py` keeps only
  the rules every question has, and `question_checks` lists those and `type(answer).rules`; a `Varied` answer's
  rules are the kit's. The stem rule gains the codes it lacked (math and images in a stem), and a figure answer
  gets its rule (CS0824; CS0338 is a try's, and the builder lists exam questions only). `Rule` moves into `answers.py`.
- **`placed(figures) -> Self`**, the answer as its question places it, given the figures the question shows (a
  try's own figure; an exam stem's): every kind returns itself, a figure answer names the one figure or raises
  `NeedsItsFigure`. The readers turn that into their pool's code (CS0338 in a try, CS0824 in an exam) and the
  edits into `EditError`; `exam._stem_figure`, `edits._asked`, `_tested` and the `kind == "figure"` branch in
  `questions.py` go.
- **`checked_in_exam(entry, name, written, misconceptions)`**, what an exam asks more of its kind: a choice's
  options against the misconceptions (moved from `exam._check_options`); others nothing.
- **`drawn(draw)` (a classmethod)**, the answer a question kit's draw makes (moved from `variants._answer`), found
  by the kit's `kind` in `Answer.KINDS`; `variants.py` asks nothing of the kind itself.
- **`hidden() -> Self`**, the answer with its key blanked, same shape: what a reviewer sees before answering
  (K3).

A guard (`tests/guards/test_answer_kinds.py`) fails on `isinstance(…, <an Answer class>)` or a comparison with an
answer kind's string anywhere in `packages/` and `apps/api/src` but `answers.py`.

## K2 · code-schema's layers

`tests/guards/test_schema_layers.py` holds `code-schema`'s modules in layers, lowest first, as `folders.test.ts` holds
the web's: a module imports only lower layers, `TYPE_CHECKING` and function-level imports included, and a module no
layer names fails. The loop goes by moving what sits too high:

- `refs.py` types the node it searches by a `Protocol` of the fields it reads, importing nothing above it.
- `provenance.py` reads a node through `Held`, a `Protocol` of the fields its receipts read, and gives back the
  caller's own node (a TypeVar), so it sits below `node` (a ruling in the build: moving the node-level functions to
  an `origins.py` above `node`, as first written here, would not do, since `node.py` reads its provenance file
  through them while it reads the folder).
- `parse_exam` takes `Around` (the node's level, the misconceptions its callouts name, its try ids) rather than the
  node.
- `draw` (with `Drawn`) moves from `variants.py` to `exam.py`, beside the questions it draws.

**#596's validator, looked at and left (a ruling in the build)**: `code-problems` borrows `code-figures`' JSON-Schema
validator and `Finding`, but it also draws figure options (`FigureKit`, `figure_findings`), so it depends on
`code-figures` for more than the validator. By #596's own rule (a layer becomes a package when something outside
depends on it alone) nothing does here, and a `code-validation` package would add a dependency without removing one.
The misleading names the audit listed are left too: the layer list says what each module is, and a rename is churn
the guard makes unnecessary.

## K3 · The review view hides, never reshapes

`ReviewQuestionOut` sends the question whole (`TryQuestion` or `ExamQuestion`, the content classes, N1.4), its
answer `hidden()` until the reviewer has answered, with `shown`, `given`, `right` and a varied question's draw. The
field-by-field `match` in `review/schemas.py` goes. The web asks it with the same control a self-test uses (K4).

## K4 · The web's answer tables

In `apps/web/src/node/answering.tsx`, one table per concern, each `{ [K in Kind]: … }`:

- **`TRYING` and `TESTING`** (a ruling in the build, against the one `ASKING` first written here): the control a
  learner answers with, one table for a try (checked as it is answered, each option's outcome drawn) and one for a
  test (collected, no feedback). The two interact differently enough that one interface would be a rewrite of what a
  learner sees; two exhaustive tables keep a kind one entry in each, with nothing drawn differently.
  `TryQuestion` and `TestQuestion` keep their frames (hints, tries, rationale; a test's place). A test is asked from
  the answer itself (hidden in review), so `testAsk`'s flattening goes.
- **`WORDS`**: what a kind is called ("a choice", "a count"), typed by kind, a figure's by its task.
- Grading's `SCORES` and `SAID` stay in `body/grading.ts`, beside `KEY` (the key as review says it), `GIVEN` (an
  answer given, in words) and `MISCONCEPTION` (what a wrong answer reveals); so
  `exam/grade.ts` grades by the table and `testAsk`'s flattening goes (a test is asked from the question itself).
- **`EDITORS`** in `studio/workbench/AnswerEditor.tsx`: each kind's fields in the builders.
- The self-test's results, the review question and the drawn preview read these tables.

A guard in `ui.test.ts` fails on a `kind` compared with "choice", "number" or "order" (either way round, or as a
`case`), and on "figure" or "sequence" compared with the kind of something that holds an answer (blocks have those
kinds too); the tables and the figures' own column kinds are its exceptions.

## What does not change

What a learner sees and does, the API's answers but review's, and the content format: no file reads or writes
differently.

## Rejected

- **A view class per kind for review**: the reshaping again, in classes.
- **One asking control for a try and a test**: the two differ in feedback and in how an answer is given; joining
  them would redraw both (the build's ruling, K4).
- **Renaming `problems.py`, `problem_file.py`, `fields.py`, `records.py`**: the layers say what each is.
- **The ten-package split**: #596.
