# M8.8 — Home (L3) and What you know (L9)

Part of M8 (#523, this part #531). **Status: direction chosen by the operator, 2026-12-19** (A, the map
leads, with B, the outline, as its List view), after they refused a first Home that wasted the page and
showed nothing of the route. [The research](../../notes/research/2026-12-19-learner-home-pages.md) is what
both directions were drawn from. Calls marked *my call* are the operator's to overturn.

## Why

The logo leads to Start, which asks a returning learner what they want to learn as if they had never been
here. Nothing remembers their route; they need its link. The Route page, for its part, forgets what is done:
known stops vanish, so it never shows how far one has come.

## Goals

- `/` puts a returning learner on their route: what is next, where it sits in the whole, what else can start.
- Their other routes are one click away, and so is a new one.
- A page shows everything they know.

*Done when:* a returning learner's Home is right: after a reload, and on a second browser once signed in.

**Non-goals:** review (#528), the weekly problem, solved problems, placement history, maps of knowledge.

**Anti-goals:** streaks, points, or a count of what is overdue (invariant 10); a next topic shown as a name
with no place.

## Decisions

### H1. Home and the Route page are one page (*my call*)

- **`/` opens the route last opened**, at its own address (`/route?goal=…`). With no route yet, `/` is Start.
- **Start is at `/start`** too, where *+ New route* leads. `/?q=…` and `/?goal=…` lead there, so the bar's
  search and shared links still work.
- Direction A drew a Home that was the Route page with tabs. Two pages with one map, one list and one
  *Continue* would drift apart, and a learner would have to learn both.

### H2. The page

1. **Tabs, one a route**, each with how far along: *Salmon 6/13* and a bar. The latest four, in the order they
   were begun so that none moves when it is opened, then a menu of the rest. *+ New route* ends the row, and **⋯** holds *Skip what I know*, *Start a new test* when one is
   unfinished, and *Remove this route*, which forgets the route and nothing that was learned.
2. **Up next**: the topic, its claim, minutes, what it unlocks, and *Continue*, the page's one big button.
   - It is the topic last answered on, if that is still to do and can start; otherwise the route's first stop.
   - With nothing left but a known goal it says the route is done and offers *Test yourself* and *+ New route*.
3. **The whole route**, as **Map | List**, with what the goal lets one do and how long is left.
   - **Map:** every stop of the whole route, the ones behind filled, the next ringed, the ready ones open.
   - **List:** every topic by subject, in two columns, each *known*, *up next*, *ready* or later.
   - A phone opens on the List. The choice is in the URL, as today.
   - A stop that only known topics needed is behind too, drawn quiet, and never called known.
4. **Beside it:** *Also ready*, the other topics that can start now; the stop that is selected, explained as
   today; and *What you know* on this route by subject, with *Test yourself* and a link to all of it.

The Route page's facts strip and its *Next up* row go: the tabs, Up next and Also ready say the same. The
reviewed connecting text stays, under the map.

### H3. What you know

- **`/knowledge`: every known topic, by subject**, in up to three columns, with *solid* or *shaky* from its
  last self-test. A topic opens its page, where *I've forgotten this* already is.
- From Home and the account menu. With nothing known yet it says so and points to Start.

### H4. How a route is remembered

- **In the evidence log** (M8.2), so it follows the account and works signed out: a new kind, **`route`**,
  `{ goals, open }`, at `v: 4`. Its `node` is the first goal.
- Written when a route is opened, once a visit and only if it is not already the latest; `open: false` when it is removed.
- *`localStorage`* was rejected: a second browser would start from nothing.

### H5. The API

- **`RouteOut.total`**: how many stops the whole route has, so that a tab needs one request.
- The page asks for the whole route beside what is left of it: the map is drawn from the first, and what is
  done is the difference.
- **`GET /api/topics?node=…`**, no sign-in: up to 100 topics as search results are given, for `/knowledge`.

## How it is checked

- `/` before and after a route is opened, with a search, with every route removed.
- Up next: the last answered, one since known, one that cannot start yet, a forgotten one, only the goal, all done.
- The map and the List: each state, and a stop that is behind but not known.
- The log: opened twice is written once; removed and opened again; two goals in either order are one route.
- In a browser, signed out and then on a second one signed in; light, dark and at 390 px.

## Open, outside this part

- Explore (M8.9) decides whether *+ New route* also leads to browsing.
