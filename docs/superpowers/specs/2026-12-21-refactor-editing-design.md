# The refactor, part 7: editing

**Status: agreed with the operator, 2026-12-21** (one endpoint, *"so we have one source of truth"*). Part 7 of [one representation](2026-12-20-one-representation-design.md)
(N2 names `Edit` and `ItemRef`); the parts list is in the journal (2026-12-20). Sections are numbered E.

**Done when** nothing compares a function's name and no prefix is cut from a string.

## E1 · What is wrong today

- **Edits are functions, and provenance knows them by name.** `@tracked` wraps 18 functions in
  `code_schema/edits.py`; `provenance.remap` compares `function.__name__` and finds arguments by position.
  An edit without a branch there is refused at run time, only on a draft with AI text. `Node.origin_mapped`
  and `ai_origins.require_mapping` exist only to catch that.
- **An item is a string cut by hand.** `block/3`, `try/x`, `exam/x`, `resource/2`, `figure/s` and `problem`
  are built in `keys.py`, `provenance.py`, `ai_drafting.py`, `assistant_chat.py`, `reading.py`, `api.py`
  and eight web files, and read by `target[6:]` and `startswith` in `ai_edits.py` (twice over),
  `ai_context.py`, `ai_drafting.py`, `Requests.tsx` and `DraftAI.tsx`. Requests and skeletons do the same
  with `node/`, `request/`, `stub/` and `need/`.
- **Provenance is a bare dict**, and `_mapped` fingerprints every item inside its loop: one field changed
  on a node with one receipt costs 318 body parses (audit, 2026-12-19).
- **An edit is three things in three places**: a function, an input class in `edit_inputs.py` and a route
  in `studio/api.py` (about 20), each writing its own change sentence; and in the web, a method and path in
  `edits.ts`.

## E2 · `ItemRef`

`code_schema/refs.py`. An abstract frozen dataclass; a subclass per kind, registered as it is defined, as
`Block` is:

| Kind | Fields | Written |
|---|---|---|
| `NodeRef` | — | `node` |
| `BlockRef` | `at: int` | `block/3` |
| `TryRef` | `question: str` | `try/x` |
| `ExamRef` | `question: str` | `exam/x` |
| `ResourceRef` | `at: int` | `resource/2` |
| `FigureRef` | `stem: str` | `figure/s` |
| `ProblemRef` | — | `problem` |

- `ItemRef.parse(text)` and `str(ref)` are the only places the text is cut or joined. A malformed or
  unknown ref is one `ValueError`, said by the API as one refusal class.
- **The written form does not change**: `provenance.json`, `Verdict.key`, scores and proposals keep their
  strings, so no content file or migration changes for it.
- Each kind answers for its item: `find(node)` (the item, or a refusal naming it), and what the AI sites
  need — its JSON payload, and the edit that puts a redraft in place (`redraft(node, value) -> Edit`). So
  `ai_edits.payload` and `apply_candidate` become one call each, and `ai_context` asks the ref for its schema.
- `Block.key(at)` returns a `BlockRef` (a try block, a `TryRef`); `review_keys`, `items` and the AI code
  hold refs and print them only at the edge.
- **The API sends and takes a ref as its string**, read through `parse` by one annotated type in `codec.py`.
- **The web** gets one `studio/refs.ts`: a constructor per kind and one parser, its kinds from the generated
  `vocabulary.ts`. Both languages run `tests/fixtures/item-refs.json` (texts that read, and texts that do
  not), as the math cases are run (N5).
- **The request queue's targets** (`node/x`, `request/y`) and **skeleton score keys** (`stub/x`,
  `need/x/y`) get the same shape in their own apps: a small class with `parse` and `str`. They are not items
  of a node, so they are not `ItemRef`s.

## E3 · `Edit` as commands

`code_schema/edits.py` keeps its name and becomes classes. `Edit` is an abstract frozen dataclass with a
`kind: Literal[...]`, registered as it is defined:

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class Edit(ABC):
    KINDS: ClassVar[dict[str, type[Edit]]] = {}
    kind: str

    @abstractmethod
    def apply(self, node: Node) -> Node: ...          # the change, as the function did

    @abstractmethod
    def describe(self) -> str: ...                    # the revision's change line

    def relabel(self, labels: Labels, after: Node) -> Labels:
        return labels                                  # how AI labels follow blocks

    def run(self, node: Node) -> Node:                 # final: the one path
        after = without_unplaced_figures(self.apply(node))
        return carry_origins(node, after, self.relabel(...))
```

- **One subclass per edit**, 18 of them (17 of today's, and `AddImage`): `SetFields`, `SetLinks`, `SetResources`, `InsertBlock`,
  `UpdateBlock`, `MoveBlock`, `DeleteBlock`, `AddExamQuestion`, `UpdateExamQuestion`, `DeleteExamQuestion`,
  `AddFigure`, `SetFigure`, `RemoveFigure`, `SetProblem`, `RemoveProblem`, `AddImage` (a record and its
  block, today two calls in a lambda), `SetImageRecord`, `RemoveImage`. The 18th tracked function, `without_unplaced_figures`, becomes a step
  of `run`; the private helpers stay functions.
- **`relabel` replaces `remap`'s branches.** Only edits that move, add or drop blocks override it; fields,
  links and resources keep the default. `UpdateExamQuestion` says its rename. The text-merging step, the
  resource match by URL and the identity for everything else stay shared, in `carry_origins`.
- **Every edit carries origins by construction**, so `origin_mapped`, `require_mapping` and the run-time
  *"AI origins need an explicit mapping"* refusal go. A count that still disagrees is a bug: an
  `AssertionError`, not a refusal.
- `without_unplaced_figures` moves into `run`, so `drafts.save` no longer applies it.
- `describe()` writes the change line each route writes by hand today (`"deleted block 3"`).
- **Image bytes are not part of an edit** (they do not go in JSON). `drafts.save` keeps its `images=` for
  the bytes an upload brings, and drops a file no record names any more, the way `run` drops a figure
  nothing places; so `RemoveImage` needs no bytes and comes through the one endpoint. *(Builder's call.)*
- **Accepting an AI proposal is a command too**: `Accepted(edit, receipt)` wraps the edit, runs it, then
  attaches the receipt to the ref the proposal names, or, for a new figure, to the figure the edit added.
  Its `describe()` is the change line (*kept AI proposal …*). It is built only by the server, from a stored
  proposal, so it is not in `AnyEdit`. `ai_drafting.accept` and `save_figure` stop wrapping closures.
  *(Builder's call.)*

## E4 · One endpoint

The operator chose one endpoint (2026-12-21), so an edit has one source of truth:

```
POST /api/studio/drafts/{id}/edits     {revision, edit, proposal?}   → SavedOut
```

- `edit` is the command itself, read by `kind` as a tagged union (`AnyEdit`, as `AnyBlock`); so the body,
  the domain class and the TypeScript type are one class. `edit_inputs.py` and the ~20 edit routes go.
- `proposal` is the composer's association for an AI figure, as `ai_figure` sends it today (its id, the copy's
  digest, the resolutions): the server checks it and wraps the edit in `Accepted`.
- **Two routes stay, because the server must do more than edit**, and both end by building an `AddImage` or
  `SetImageRecord` and saving it through the same path:
  - **an upload** is multipart: the bytes and the command as one JSON field;
  - **an image from Commons** fetches the file and its credit first.
- `POST images/{file}/file` (a new file under an image's name) goes: nothing calls it. *(Builder's call.)*
- Refusals are as now: stale CA0203, the edit's own `EditError`, unfaithful files, a body that does not read
  (CA0013).
- **The web**: `edits.ts` keeps its constructors, now returning the `Edit` union from `schema.ts`, and
  `sendEdit` posts it; the method-and-path table goes. `useDraftEdit` is unchanged for its callers.

## E5 · Typed provenance

`code_schema/provenance.py` keeps the file format (version 1) byte for byte and types it:

- `Provenance(receipts: Mapping[str, Receipt], items: Mapping[ItemRef, Binding])`, `Receipt(model,
  prompt_id, settings, sources)`, `Settings`, `Source`, `Binding(fingerprint, receipts, baseline)`: frozen
  dataclasses. `read_provenance` builds them with the same checks and codes (CS1200–CS1203);
  `write_provenance` writes the same JSON.
- `Node.provenance: Provenance | None`. **Its `items` stay keyed by the written ref** (`"block/3"`), with
  `binding(ref)` to look one up by an `ItemRef`: the stored document, the API's `provenance` and the web's
  `items[key]` keep their shape exactly, and the codec needs no hook. `items(node)` returns refs.
  *(Builder's call; the index is rebuilt anyway when this lands, from files that do not change.)*
- **Fingerprints are taken once per edit**: `carry_origins` computes the node's items once and looks them
  up. A budget test holds it: one field set on a node with a receipt parses the body at most once.
- `attach` takes a ref. `Revision.origins` stores `items` as JSON, as now.

## E6 · Tests and guards

- `tests/fixtures/item-refs.json`, run by pytest and vitest.
- **Every edit kind keeps a receipt**: one test, parametrised over `Edit.KINDS`, runs each kind on a draft
  with AI text and checks that the receipts follow (it fails today for any edit `remap` does not name).
- **Every edit kind round-trips** through the API's JSON and is described.
- **A guard for the done-when**: no source file in `packages/`, `apps/api/src` or `apps/web/src` slices or
  prefix-tests an item, target or score key outside its ref module. Watched failing on today's tree first.
- The provenance budget above.

## E7 · Not in this part

- The review question's flat shape (left from part 6): part 11, with the web's other views.
- `TryQuestion.tsx`'s branches per kind: part 11.
- Kits, jobs, the Studio split: parts 8–10. `studio/editing/` in the web waits for part 11.
- No change to what a learner or an author sees.

## Approaches rejected

- **Keeping a route per edit** (E4), each building its command from an input class: two classes per edit,
  and the path written on both sides, where #570 was found.
- **`ItemRef` as a plain `NamedTuple(kind, id)`**: still a string match on `kind` in every caller; the
  subclass is what lets a ref find its item and redraft it.
- **Changing the written form of refs** (to JSON objects): a content-format change and a migration for
  nothing the classes do not already give.
- **Similarity matching for origins**: rejected already (`ai_origins`: similarity is not authorship).
