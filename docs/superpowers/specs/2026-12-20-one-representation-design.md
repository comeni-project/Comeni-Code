# One representation

**Status: agreed with the operator, 2026-12-20**, from the
[code audit](../../notes/research/2026-12-19-code-audit.md): *"stuff should have one source of truth …
you can change everything, this is prior to v1 release"*. It replaces the package list in the
[architecture spec](2026-09-17-comeni-code-architecture-and-roadmap-design.md) (R2) and nothing else there.
Each part still gets its own short spec. Sections are numbered N.

## N1 · The rules

1. **A fact is written once.** A list of values, a limit, a name's shape, a code or a sentence has one
   home. Everything else imports it or is generated from it.
2. **A thing has one class.** A block, an answer or a resource is the same class when it is read from a
   file, edited, stored, sent and reviewed. Nothing is copied field by field.
3. **The data class is the interface.** A thing is an abstract dataclass that says which methods every
   kind must have; each kind is a subclass that implements them. What kinds share sits in a class between.
   No `if kind ==` in a caller, and no helper object standing beside the data.
4. **A view hides; it never reshapes.** Where a reader must not see something, such as an answer key
   before a reviewer answers, the view leaves that field out and shares the rest.
5. **A value is computed in one language.** N5 lists the only exceptions.

**The measure:** adding a block type is one Python class and a line in each of two web tables, how a page draws it and how
Studio edits it; two, so that a learner does not download the editors.
Today it is about 20 places. A missing piece is a type error or a failed test, never a surprise on a page.

## N2 · The node

`Node` and everything in it stay plain frozen dataclasses in the pure packages. What changes:

- `Block`, `Answer`, `NodePart` and `Figure` are **abstract dataclasses**. Each kind subclasses one, carries
  its `kind: Literal[...]`, and implements reading, writing, its label, its plain text, its score and its
  checks. Defining the class registers it; a kind that lacks a method cannot be created.
- A node's body is parsed **once**, when it is read. `node.blocks` is a field, not a property that parses.
- `NodeFiles` is a node's files, in place of up to nine loose arguments.
- `ItemRef` is one thing in a node (`block 3`, `exam question x`), parsed and printed in one place.

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class Block(ABC):
    KINDS: ClassVar[dict[str, type[Block]]] = {}  # filled as each kind is defined
    kind: str

    @classmethod
    @abstractmethod
    def read(cls, argument: str, inner: str, report: Report) -> Self | None: ...

    @abstractmethod
    def write(self) -> str: ...

    @abstractmethod
    def label(self) -> str: ...


@dataclass(frozen=True, slots=True, kw_only=True)
class Titled(Block):
    """Markdown under a title: what a callout and an example share."""

    title: str
    markdown: str

    def label(self) -> str:
        return self.title


@dataclass(frozen=True, slots=True, kw_only=True)
class Example(Titled):
    kind: Literal["example"] = "example"
```

The same shape holds outside the node: `Edit`, `DomainError`, `Job` and `Connection` are base classes whose
subclasses fill in what differs. Inheritance stays two steps deep at most, and a subclass only adds or
implements; it never undoes its parent.

There are exactly two codecs: **files** (YAML and MyST, for git) and **JSON** (for the database and the
API). Fingerprints and digests are taken from the JSON one.

*Rejected:* **a `BlockType` strategy object beside each plain record**, as the audit first drew it — two
classes per kind to keep in step (operator, 2026-12-20). **Pydantic models as the domain classes** — it puts a framework in the pure packages, and
Pydantic already reads and writes dataclasses. **Generating Python from a schema language** — a second
language to learn, and the classes are the schema.

## N3 · The database

An indexed node is **one JSON document**, with columns only for what is queried: id, region, title,
level, minutes, how many exam questions it holds. Two other tables stay: needs, goes-deeper and related
links, which are queried as a graph, and image bytes. The question, exam question, resource, figure and
problem tables go, and so do `snapshot.py` and the row builders. Computed values (a figure's, a problem's
sample) are stored beside the document and rebuilt with it.

A live index never changes, so it is read once per build and kept in memory by its id (#103).

Jobs that call a model share one `Job` record and one set of states, in place of five.

*Rejected:* **keeping the tables** — nothing queries them by field, and each is another copy to keep
right. **Reading files at request time** — no history of builds, and a server would need a checkout.

## N4 · The API and the web

- The API's schemas **embed the domain classes**. `QuestionOut`, `StudioQuestionOut`, `ResourceOut` and
  the like go.
- Closed lists are typed as such, so `schema.ts` carries real unions. Limits, labels and starters are
  generated into one file beside it, from Python, and CI fails when it is stale.
- The web dispatches on `Record<BlockKind, …>`: leaving a kind out does not compile.
- One error class per code, holding its code, status and sentence; one handler; one refusal reader in
  the web.

## N5 · What may exist twice

Only what a learner's browser must do without a request, each with one file of cases that both languages
run:

| Rule | Cases |
|---|---|
| Grading an answer | to write, starting with the two known disagreements |
| Random draws, for a test that can be taken again | to write |
| Finding formulas | `tests/fixtures/math-cases.json`, as now |
| The route walk, once in the web as `RouteGraph` | to write |

**Checking and computing figures and problems leaves the browser.** The composer sends its working copy,
debounced, and draws what comes back. This reverses M6.5's decision to check in the browser: it costs
Studio authors a request per pause in typing, and nothing for learners. It removes about 900 lines and
the largest set of copies.

## N6 · Packages and apps

**Superseded for the packages (2026-12-26, #596):** the ten-package split is dropped; `code-schema`'s
modules get layers held by a guard instead, and a layer becomes a package only when something outside
depends on it alone. The reasoning is on the issue; the part that builds the guard records it.

As the audit's Section 7: ten pure packages, dependencies pointing one way, each declaring its own codes;
and `studio` split into `drafts`, `review`, `landing`, `requests`, `tracks` and `assist` over a small
`core`. An app uses another only through its services.

**Migrations start again**, with a rebuilt local database. Local drafts and accounts go; nothing is hosted.

Codes already published never change meaning. The content format changes only where a part's spec says so;
the content repository holds no nodes yet.

## N7 · Guards

Each is watched failing first:

- **One home per list.** A test finds any declared list written out in a second file, in either language.
- **Budgets.** Queries and parses per Studio request, as tests.
- **Registries are complete.** Every kind has every behaviour, a drawing and an editor.
- **Directions.** Packages and apps import only what N6 allows; no imports inside functions.
- **Generated files are fresh**, as `openapi.json` and `tokens.css` are today.

## N8 · Not in this

No new features, no redesign of a screen, no change to what a learner sees but the defects. The route
stays computed, and `weave` is not touched.
