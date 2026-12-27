# Answer kinds end to end — plan

Spec: `docs/superpowers/specs/2026-12-27-answer-kinds-design.md` (K1–K4). Branch `refactor/answer-kinds`, stacked on
#599. Each task: its guard or test first, watched failing; then the change; the suites green; a commit.

1. **K2, the layers.** `tests/guards/test_schema_layers.py` (layers, every import kind, unplaced modules); watch it fail
   naming the loop. Then `refs.py`'s `Protocol`, `origins.py`, `parse_exam(level=, try_ids=)`, `draw` into
   `exam.py`; callers in `packages/`, `apps/api`, tests. Commit `refactor(schema): code-schema's modules import
   downward`.
2. **K2, code-validation.** A new pure package (`packages/code-validation`: `validate`, `Finding`, its codes' prefix
   kept), the workspace and purity allowlists; `code-figures` and `code-problems` import it. Commit.
3. **K1, the answer.** `tests/guards/test_answer_kinds.py` first (fails on today's `isinstance` and kind strings).
   Then `rules`, `placed`, `checked_in_exam`, `drawn`, `hidden` on each class; the readers, `edits.py`, `variants.py`
   and `question_rules.py` call them. A test per hook (a figure answer placed, refused unplaced in each pool; a choice's
   exam rules; every kind hidden keeps its shape; the stem rule's new codes). Commit.
4. **K3, review.** `ReviewQuestionOut` as the question whole, answer hidden until answered; a test that the key is
   absent before and present after; openapi and the web's types. Commit.
5. **K4, the web.** The `ui.test.ts` guard first; then `node/answering.tsx` (`ASKING`, `WORDS`), the misconception in
   grading, `TryQuestion`, `TestQuestion`, self-test results, review question and the drawn preview on the tables,
   `EDITORS`. Page tests stay green but for queries listed in the journal. Commit.
6. **Close.** Screens compared before and after (Firefox or the CDP script), journal, CLAUDE.md's Layout, full CI and
   the stack check, a fresh reviewer, its findings fixed test-first, the PR.
