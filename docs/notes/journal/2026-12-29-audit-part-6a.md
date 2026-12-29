# 2026-12-29 · The second audit's part 6a: the web's access

Branch `fix/web-access`, stacked on part 5 (#603). [Spec](../../superpowers/specs/2026-12-29-web-access-design.md),
written before the build. 6b, the older Studio pages, follows on its own branch.

## Done

- **D1: errors are said aloud.** `ErrorNotice` and `FormErrors` are `role="alert"`. A refused form takes focus to
  its first invalid control. The placement page focuses the notice itself, where it had wrapped one alert in
  another.
- **D2: every routed page names itself** (`usePageTitle`; Studio's shell names each Studio page from
  STUDIO_PAGES, and a topic's page its topic). `FocusOnNavigate` moves focus to the new page's `h1` on a new path,
  never on the first load, with no focus ring drawn. A guard fails on a routed page with no title.
- **D3: `FieldScope` keeps a field's hint and errors.** The Settings tab's controls take their whole wiring, and
  the Interaction step's fields carry the findings at their path.
- **D4: `ShortcutScope` / `useShortcut`, with one `typing` check.**
  - Review: j/k and a/r, the panel's as callbacks.
  - Tracks: j/k.
  - Requests: 1–3 and h, each guarded by its button's condition.
  - The slash stays page-wide.

  A guard fails on a document key listener anywhere but the menu and search (three before).
- **D5:**
  - `FormField` goes to `ui/`; `useDryRun` and `useLeaveGuard` to `studio/editing`; `DrawnQuestion` to
    `studio/shared`.
  - One `FIELD` string for four Studio pages.
  - `test-kit.fixture.tsx`.

## Rulings

- **Keys need focus in their region,** which a click in it gives (the scope takes focus itself). Review's tests
  focus the region; a key from the heading does nothing, now tested.
- **The Interaction step's field findings** now read `CS1030 message` in the field's own note style. The code is
  no longer set in mono there; other findings are unchanged.
- **Only the exact copies of the input class string** got one home. Assistant and Draft AI draw their fields at
  another size, and 6b rewrites both pages.

## Visible changes

None in the shots. Start, a topic, Explore, Requests, Implementing, Tracks, Review and a draft's Settings were
shot at 1440 in light before and after, and are identical. Dark and sign-in were not shot: the run stalled on
sign-in, which a signed-in session leaves.

## Next

6b (the older Studio pages), then part 7 (#597).
