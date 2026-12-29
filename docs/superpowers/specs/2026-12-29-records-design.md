# Records write themselves (second audit, part 8)

**Issue:** #607, under #597. **Agreed:** the operator delegated the call (2026-12-29) and asked for spec,
plan and build in one go. **Done when:** adding a field to a node is one entry, and a guard fails on a
second list of a node's fields.

The second audit (§ Packages, #598) found four structural copies no earlier part covered. Each is a
fact written in more than one place, the thing the one-representation spec (2026-12-20) exists to stop.

## R1. A node's own fields are one record

**Today** a node's own fields (title, claim, region, level, minutes) are written out in `Node`, the
field specs, the writer, `parse_node`, `SetFields`, provenance's node item, review's `_FIELDS`, and four
API shapes (`DraftNodeOut`, `NewNodeIn`, `StartWorkIn`, `ReviewFieldsOut`); the services that open a new
node take them as five keyword arguments.

**Decided:**
- `NodeFields`, a frozen dataclass, holds the five. **`Node` extends it.**
  `CORE_FIELDS` is the names of `NodeFields`' fields, never written out; `LINK_FIELDS` is the names of
  the three link fields, derived from `LINK_KINDS`.
- `NodeFields`, the specs (`fields(regions)`), `SCHEMA` and `MAX_MINUTES` live in a new module,
  `node_fields.py`, below `provenance` (which reads the names); `node.py` re-exports them.
- `fields(regions)` (the specs) is checked against `CORE_FIELDS` by a test; each `Spec` gains `read`,
  what the raw YAML value becomes (`Level` for level). The writer, `parse_node`, `SetFields`, provenance
  and review read `CORE_FIELDS` and `LINK_FIELDS`.
- The API's Studio shapes (`DraftNodeOut`, `NewNodeIn`, `ReviewFieldsOut`) inherit one
  `NodeFieldsSchema` (`content/schemas.py`), held equal to `CORE_FIELDS` by a test. `open_new` takes a
  `NodeFields`. The web's settings tab names a field as `keyof NewNodeIn`, not a union of its own.
- `NodeFields` and `Node` are keyword-only: reordering the fields put `id` after them, and a
  positional `Node(...)` would have been misread silently (mypy found two).
- `SetFields`, an edit command typed for the API, keeps its five optional attributes; a test holds
  them equal to `CORE_FIELDS`.
- **The guard:** `CORE_FIELDS` joins the one-home guard's lists, so a literal list of three or more of
  its names anywhere is a failure.

**Not changed:** `StartWorkIn` (starting a draft from a request) is not the record: its title is the
request's, its level has a default, and it bounds its values. The learner's views (`NodeOut`, `StopOut`, `ResultOut`) carry a resolved `Region`, not
the region's name, and only some fields; they are views, not the record, and stay as they are. The JSON
of every route is unchanged.

**Rejected:** a node holding a nested `fields` value (`node.fields.title`): it would change every
reader and the API's JSON for nothing a reader gains. Pydantic models generated from the dataclass at
import: magic that mypy and the OpenAPI export cannot see.

## R2. A record writes itself

**Today** records are read where they are defined but written in `writer.py` (`_image`, `_resource`,
`_question`, `_exam_question`), while an answer already has its `written`.

**Decided:** `ImageRecord`, `Resource`, `TryQuestion` and `ExamQuestion` each get a `written` property,
beside their reader, in the spec's field order; the writer only orders the files and dumps. Output is
byte-identical (the writer's round-trip tests and the Salmon fixtures hold it).

## R3. Provenance is keyed by a typed ref

**Today** `Provenance.items` is keyed by `str(ref)`, and `_bound`, `attach` and `read_provenance` turn
refs into strings and back by hand.

**Decided:** `Provenance.items: Mapping[ItemRef, Binding]`. A key is parsed once, by `ItemRef.parse`,
where the file is read (`Provenance.of`), and written once, as `str(ref)`, in `json()`. An unreadable key
is CS1202, as an unknown one is today. The file and the API's JSON are unchanged.

## R4. One kit base

**Today** `Kit` and `QuestionKit` share six members (the registry, name, schema, about, example, rules);
schemas are loaded three ways; a problem kit's mistakes and their sentences are two maps keyed alike,
one of them by lambdas.

**Decided:**
- `code_problems/registered.py`: `Registered`, the shared base. A family root (`Kit`, `QuestionKit`)
  declares its own `KITS`; each concrete kit registers into its family's. `schema_of(name)` there is the
  one way to read a kit's schema.
- `Mistake(says, made)`, beside `Kit` (only a problem kit has mistakes, and `made` takes its `Case`):
  a kit's `mistakes` maps a name to one record; `says` and the lambdas go. The API's `KitMistakeOut`
  reads `mistake.says`.
- A second kit of a name already in its family is refused as it is defined, as a figure kit's is.

**Rejected:** one registry for both families (a problem kit and a question kit may share a name).

## Not in this part

The audit's N6 (the packages split) was decided as dropped (#596).
