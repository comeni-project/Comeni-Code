# 2026-12-20 · The refactor, part 6, in progress: one document

Branch `refactor/one-document`. **Only `packages/` and `tests/` are done; the API and the web do not run on it yet.**

## Done (code-schema)

- `Node.blocks` is the field and `Node.body` is written from it; `ExamQuestion.stem` is blocks, `stem_text` its text.
- `Varied` has its own kind, `varied`; `asks` is the kind of question it makes. `AnyBlock` and `AnyAnswer` are the
  unions a schema reads.
- The edits settle a question themselves: a stem as it will be read back, a figure question's answer from its figure.
  So the API needs no input classes for questions.

## Next, in order

1. **Index**: a `Node` row is its id, folder and document, the JSON Pydantic writes of the dataclass, kept as **text**
   (jsonb drops exponents and reorders keys). `NodeImage`, `Region`, `Provider` and `IndexBuild` stay. The link, question,
   exam, resource, figure and problem tables, `snapshot.py`, `numbers.py` and the row builders go.
2. **The live index in memory**, read once per applied build (its id is the key), under the shared rebuild lock (#103).
   Reads, goals, routes and Studio use it. Tests that change a registry row must forget it.
3. **The API sends the classes**: `TryQuestion`, `ExamQuestion`, `Resource`, `Link`, `ImageRecord`. A node page adds its
   providers' names, an exam pool its level, a draft the ids of its approved questions. Views stay where something is
   computed or hidden: figures (`derived`), problems.
4. **The web**: `question.answer` is a tagged union; one table by answer kind for asking, grading, editing and results.
5. Fresh migrations, then reset the local database (the operator agreed, 2026-12-20).
