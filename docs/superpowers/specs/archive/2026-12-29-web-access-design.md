# The web's access and its older Studio pages (the second audit's part 6)

**Status: agreed with the operator, 2026-12-29** ("yeah keep going", after part 6's outline). Part 6 of #597. The
audit: `docs/notes/research/2026-12-26-code-audit-2.md`, "The web's pages and access". Built in two PRs: **6a**
(access, D1–D5) and **6b** (the older Studio pages, D6), since the second rewrites six pages of 370–615 lines.

## Why

- **Errors are not announced.** `ErrorNotice` (121 uses) and `FormErrors` have no live region, and a failed form
  leaves focus where it was.
- **No page sets a title, and navigation leaves focus where it was.** A screen-reader user hears nothing change.
- **Two fields go undescribed.** The Settings tab and the composer's Interaction step lay out their own fields
  with `FieldScope`, but draw their hints and errors by hand, so their controls are neither described nor marked
  invalid.
- **Single-key shortcuts act from anywhere** (WCAG 2.1.4): "a" approves on the review page through a `document`
  event; j/k and 1–3/h likewise; the typing check is written three ways.
- **The M5/M7 Studio pages hold busy and error state by hand**, with inline URLs.
- **Small things:**
  - pages import pages;
  - `account/FormField` is used by Studio;
  - an input's class string is copied about 15 times;
  - test kits sit among product files without the `.fixture` suffix.

## D1 · Errors announced

- `ErrorNotice` and `FormErrors` are `role="alert"`, so a screen reader says them as they appear.
- A form whose submission is refused moves focus to its first invalid control: `FormErrors` does it, being the one
  place a refused form shows.

## D2 · Titles, and focus on navigation

- `usePageTitle(name)` (`layout/title.ts`) sets `document.title` to `name · Comeni Code`, or `Comeni Code` alone for
  Home. Every page the routers name calls it; a node's page names its node.
- On navigation (a path change, not the first load), the shell moves focus to the page's `h1` (made focusable
  with `tabIndex={-1}`), or to `main` when there is none.
- A guard (`ui.test.ts`) fails on a page component the routers name whose file does not call `usePageTitle`.

## D3 · `FieldScope` draws what it is given

- `FieldScope` takes `hint` (the node) and `errors` (the strings), as `Field` does, and keeps them in its context.
- `FieldNotes` with no values draws its scope's, so a page that lays its field out by hand still describes its
  control and marks it invalid.
- The Settings tab passes its hint and problems. The Interaction step passes each field's hint and the findings at
  its path (`interact.<key>`); findings elsewhere stay below the fields.

## D4 · One shortcut scope

- `ui/shortcuts.tsx` holds `ShortcutScope`, an element that handles keys pressed while focus is inside it, and
  `useShortcut(key, run)`, which registers a callback with the nearest scope. Typing in a field, a select or
  editable text, or holding a modifier, never triggers a key: one `typing(event)` check.
- **Review:** the queue and the open block are one scope, with j/k to move and a/r to approve or request changes,
  registered by the panel as callbacks, not `document` events.
- **Tracks:** the text list is a scope (j/k).
- **Requests:** the decision panel is a scope (1–3, h).
- **The top bar's "/"** stays global, as search's slash is everywhere, but uses the same `typing` check.

*Rejected:* keeping document-wide keys behind a setting. WCAG 2.1.4 asks for one of turning off, remapping or
focus scope; a scope needs no setting, and these keys belong to one region each.

## D5 · Small things

- `account/FormField` moves to `ui/` (Studio and the account pages both use it).
- The input class string has one home (`ui/classes.ts`, `INPUT`).
- Pages stop importing pages: what `composer/` and `review/` take from a sibling page moves to `studio/shared/` or
  `studio/editing/`.
- Test kits end in `.fixture.ts(x)`.

## D6 · The older Studio pages (6b)

Requests, Implementing, Skeletons, Tracks, the assistant and Draft AI:
- each fetch and change goes through `api/` fetchers with `useMutation` / `useQuery`, so busy state and errors are
  React Query's;
- each page then splits by its parts (list, detail, decision) so no file passes about 300 lines;
- visible behaviour stays as it is.

## What does not change

- Every route, every word on a page (but the titles), and every refusal.
- The tokens and the boards.
- The shortcuts' keys. They now need focus inside their region, which a click in it gives.

## Rejected

- **A data router with `handle.title`.** The app's routes are JSX `<Routes>`, and moving them is a change of its
  own; a hook per page is one line, and the guard keeps it whole.
- **An app-wide live region fed by a store.** `role="alert"` on the notice is what the notice is; a store would be
  a second copy of each error.
