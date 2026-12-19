# M8.8 — Home (L3) and What you know (L9)

Part of M8 (#523, this part #531). **Status: H2 and H3 are being redrawn.** The operator
refused the first Home (2026-12-19): it wasted the page and showed nothing of the route. Two directions are
on the boards, from [the research](../../notes/research/2026-12-19-learner-home-pages.md); this spec follows
the one chosen.

## Why

The logo leads to Start, which asks a returning learner what they want to learn as if they had never
been here. Nothing remembers their route; they need its link. Home should put them back where they were
in one click.

## Goals

- `/` opens on the next topic of the route last opened, with one button.
- A learner's other routes are there, and so is a way to begin another.
- A page lists what they know.

*Done when:* a returning learner's Home is right: after a reload, and on a second browser once signed in.

**Non-goals:** review (#528) and the weekly problem, which v1 does not have; solved problems and placement
history; maps of knowledge; anything about other learners.

**Anti-goals:** streaks, points, or a count of what is overdue (invariant 10); a page that must be read
before it can be used.

## Decisions

### H1. One address

- **`/` is Home once a route has been opened**, and Start until then. A search or a goal in the URL
  (`/?q=…`) is always Start, so the bar's search and shared links do not change.
- *A separate `/home`* was rejected: the logo would have to choose between two pages.

### H2. Home

1. **Carry on:** the goal, the next topic, how far along (*6 of 17*, with a bar), and *Continue*, which
   opens that topic on its route. The goal's name opens the route.
   - **The next topic** is the one last answered on, if it is still on the route; otherwise the route's
     first stop. A forgotten topic is a stop like any other (#549).
   - When only the goal is left, it is the next topic; when that is known too, the card gives way to the
     next unfinished route.
2. **Other routes,** latest first, each with how far along or *done*. Five, then *Show all*. The **⋯** menu
   removes one, which forgets the route and nothing that was learned.
3. **Learn something new:** Start's field, which leads to Start's answer.
4. ***What you know · 9 topics*.**

No map (*my call*; W6.2 drew the route on Home): it is one click away, and it pushed the button that matters
off to the side.

### H3. What you know

- **Every known topic, by subject,** with *solid* or *shaky* from its last self-test. One never tested says
  nothing. A topic opens its page, where *I've forgotten this* already is.
- **No maps of connected areas and no List switch** (*my call*; W6.2 L9 had both). With one or two routes the
  map is the route again, and the list answers the question.
- At `/knowledge`, from Home and the account menu. With nothing known yet it says so and points to Start.

### H4. How a route is remembered

- **In the evidence log** (M8.2), so it follows the account and works signed out: a new kind, **`route`**,
  `{ goals, open }`, at `v: 4`. Its `node` is the first goal.
- Written when a route is opened, only if it is not already the latest; `open: false` when it is removed.
- *`localStorage`* was rejected: a second browser would start from nothing.
- The server stores it as any entry and derives nothing.

### H5. The API

- **`RouteOut.total`**: how many stops the whole route has, so that one request says both *6* and *17*.
- **`GET /api/topics?node=…`**, no sign-in: up to 100 topics as search results are given, for the page of
  what is known. One that is gone is left out.
- Home asks one route for each one it shows.

## How it is checked

- `/` before and after a route is opened, with a search, with every route removed.
- The next topic: the last answered, one since known, a forgotten one, only the goal, everything known.
- The log: opened twice is written once; removed and opened again; two goals in either order are one route.
- Signing in on a second browser shows the same Home.
- In a browser, light, dark and at 390 px.

## Open, outside this part

- Explore (M8.9) decides whether *Learn something new* also leads to browsing.
