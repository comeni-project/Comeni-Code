# Guards and shared cases (the second audit's part 7)

**Status: agreed with the operator, 2026-12-29** ("go ahead"). Part 7 of #597, the last. The audit:
`docs/notes/research/2026-12-26-code-audit-2.md`, "Guards and N5", with the housekeeping minors of "Packages" and
"The rest".

## Why

Each guard is honest about what it holds, but most have a hole a real violation fits through. Six have no
planted test, so nothing shows they ever fail. N5 asks that a rule written in both languages be held to one
file of cases. Four such rules have none, and in one of them, conflict resolution, the two sides already
disagree.

**Done when:**
- each hole the audit names is closed, with a planted case that fails without the fix;
- every guard has a planted test;
- each of the four rules has a case file both languages read;
- the housekeeping minors are done.

## G1 · The guards' holes

| Guard | Hole | Closed by |
| --- | --- | --- |
| one-home | checks the lists it names, not every list sent to the web | also every list in `code_api.vocabulary.LISTS` |
| `ui.test.ts` own controls | an `// own control:` comment anywhere exempts | an exemption is a file and line count in a table inside the guard, with its reason; a comment no longer exempts |
| `ui.test.ts` one walk | misses a recursive walk | a function that calls itself over the needs is a walk |
| `folders.test.ts` | misses bare imports (`import "./x"`) and imports of test files | both read |
| app guard | misses `import code_api.x._y`, and the root modules | both read, and each root module may name no app (as `api.py` and `celery.py` already) |
| `test_refusals` | misses `get_object_or_404` (a refusal with no code) | found anywhere in the API |
| six guards with no plant | cut keys, no browser checks, one stuck rule, evidence private, the LiteLLM door, diagnostic ownership | a planted case each |

## G2 · Shared cases (N5)

Each is a JSON file in `tests/fixtures/`, read by a Python test and a vitest test:

- **`rng-cases.json`:** seeds and the first draws of `below(n)`. `code_problems.Rng` and the web's `Rng` must
  give the same.
- **`resolution-cases.json`:** a candidate, its conflicts and the choices made, and the value they make or the
  refusal. `assist._replay.resolve` and the web's `resolved` must agree. The web takes the server's rules: a
  choice for a path in no conflict, a side that is not one, or a choice that is neither a side nor exactly a
  value is refused.
- **`image-names.json`:** an uploaded file's name and type, and the name the web gives it, which the server's
  `images.NAME` must accept.
- **`evidence-entries.json`:** each kind of event, and the entry the web writes for it, which the server's
  evidence schema must accept.

## G3 · Housekeeping

- **Dead code goes:** `figures.figure_texts` and `Lines.root`. Comments citing deleted files (`schema.py`,
  `validate.ts`) are corrected.
- **Copies get one home:** `kmers_of`, the DNA letters and the CS1022 file-name check.
- **Finished part specs and plans move to `archive/`,** and `specs/README.md` says what is built.
- **CLAUDE.md's layout names the folders it misses,** within its 300 lines.

## G4 · Test hygiene

- **No `sleep` races:** a test waits for the condition, not for time.
- **Real-time waits of 2–3 s become fake timers,** or a wait on the event.
- **#426's flake is found and fixed,** or its cause stated on the issue.

## Not in this part

The packages' structural items (a `written` per record, one tuple of field specs, provenance keyed by a typed ref,
the two kit bases) were in no part of #597. They are listed as a follow-up for the operator to order.
