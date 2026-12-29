# 2026-12-29 · The second audit's part 6a: the web's access

Branch `fix/web-access`, stacked on part 5 (#603). [Spec](../../superpowers/specs/archive/2026-12-29-web-access-design.md),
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

## The fresh review

Nothing Critical. Its four Important findings are fixed test-first:
- **Requests' keys had no box to click into** (`display: contents`). The whole request panel is now the scope, a
  real box with the aside's layout, and a test clicks its text and presses 1.
- **Focus on navigation looked once, one frame in.** Now it:
  - skips redirects;
  - prefers `main h1`;
  - waits up to a second for a heading that comes with its data;
  - leaves focus where the new page put it inside `main`;
  - moves it from a link that stays (the rail).

  Six tests cover these.
- **The title guard passed what it could not resolve.** It now resolves each routed name (multi-line and aliased
  imports, local components), fails on one it can't, and checks the call sits in that component's own function.
  Each Studio route needs a STUDIO_PAGES entry. A planted router shows it failing.
- **The two untested parts** (the form's focus move, navigation's focus) are tested. The age box is now marked,
  described and focused when refused.

Its minors:
- **Fixed.**
  - A focused notice is no alert as well.
  - Notices inside a live region, or shown twice for one failure, are `quiet`.
  - `FieldNotes`' `null` means none.
  - A key two parts share survives either going.
  - `typing()` lets a tick box through and reads `contenteditable="false"` right.
  - The key-listener guard sees `window`, keyup/keypress, `onkey…` and `ui/`.
  - `CONTROL` names the class string, and the stale `NOT_APP` entry is gone.
  - Studio's unknown paths read "Not found".
  - A draft's workbench names its draft (`usePageTitle` takes a depth; the deepest name wins).
- **Ruled.**
  - **The account forms' alert stays `display: contents`.** A box would add the form's gap around an empty
    region on every account page. Current engines expose its role.
  - **The route page's focus lands on its heading,** below Up next. The heading names the page, and the tabs
    above it are a keystroke back.

## Visible changes

None in the shots. Start, a topic, Explore, Requests, Implementing, Tracks, Review and a draft's Settings were
shot at 1440 in light before and after, and are identical. Dark and sign-in were not shot: the run stalled on
sign-in, which a signed-in session leaves.

## Next

6b (the older Studio pages), then part 7 (#597).
