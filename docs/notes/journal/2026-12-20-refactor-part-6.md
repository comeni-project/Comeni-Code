# 2026-12-20 · The refactor, part 6: one document

Branch `refactor/one-document`.

## Done (code-schema)

- `Node.blocks` is the field and `Node.body` is written from it; `ExamQuestion.stem` is blocks, `stem_text` its text.
- `Varied` has its own kind, `varied`; `asks` is the kind of question it makes. `AnyBlock` and `AnyAnswer` are the
  unions a schema reads.
- The edits settle a question themselves: a stem as it will be read back, a figure question's answer from its figure.
  So the API needs no input classes for questions.

## Done (the API and the web)

- **A node is one document**: the `Node` as JSON text, beside its id and folder. Six tables, `snapshot.py`,
  `numbers.py` and the row builders are gone. `codec.py` is the one JSON codec, Pydantic reading the dataclasses.
- **The live index** (`content/live.py`) reads an applied build once and holds it: a node page, a route, a search
  or a pool now costs one query, the build's id, where they cost one to nine. The link table went with the
  rest: nothing queried it once the graph was in memory.
- **The API sends the classes**: `TryQuestion`, `ExamQuestion`, `Resource`, `Link`, `ImageRecord`, `Region`. A
  node page adds its providers' names, a pool its level, a draft the ids of its approved exam questions. A body
  the API cannot read is CA0013, with a sentence, not Ninja's error list.
- **The web reads an answer by its kind, from tables**: grading, the right answer in words, and the editor's
  kinds and blanks. A figure answer carries its own selections, so grading no longer needs the figure.
- **Migrations started again**; the local database was rebuilt (operator, 2026-12-20).

## Decisions made, and why

- **The document is text, not jsonb**: jsonb reorders a figure's keys and drops an exponent, so a node would not
  read back as its files.
- **Views stay where something is computed or hidden**: `FigureOut` (`derived`), the learner's problem, the
  review question (its key held until answered). Everything else is the class.
- **A varied answer has its own kind**, `varied`, and says what it `answers`: the file writes both, and the web
  narrows on `kind` alone.

## Left for later parts

- `TryQuestion.tsx` still draws each kind in one branch of JSX; part 11 makes the asking side a table too.
- The review question is still a flat view of an answer; part 7 (editing) or part 11 can give it the class.

## What was planned, in order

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

Next: part 7, editing as commands.
