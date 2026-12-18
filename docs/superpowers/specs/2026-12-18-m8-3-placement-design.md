# M8.3 — Placement (L2)

Part of M8 (#523, this part #526). **Approved by the operator, 2026-12-18**, with the two
calls marked *my call*.

## Why

A route to *Salmon* is 17 stops, and it starts at *DNA and genes*. A biologist already knows the
first four. Today the only way to say so is to open each page and pass its checks, or to edit the
URL. Placement (W6.2 L2, tutor spec T3) asks a few questions before the route starts, and drops what
the learner shows they know.

## Goals

- From Start or the Route page, a learner answers **at most one question per stop** and the route
  shortens as they answer.
- A stop is dropped **only by a right answer**. "I don't know this yet" keeps it.
- **"You told us"** changes which questions come first, and never marks a node known.
- It works signed out, and can be left at any point with everything answered so far kept.

*Done when:* placement on the Salmon fixtures drops known stops, and never marks one from a hint
alone.

**Non-goals:** testing out of the goal or of a whole route (M8.7), results per node (M8.7), seeded
questions (M8.6), step backs (M8.4), Home's way in and the placement history (M8.8).

**Anti-goals:** a score; a model call; a route computed in the browser; a node marked known that
the learner was not asked about.

## Decisions

### P1. The question comes from the node's exam pool

1. **The exam pool (chosen).**
   - Every node Studio lands has one: the checklist refuses a draft with fewer than four exam
     questions. Try questions are only advised (CS0340).
   - T7.1 keeps the pool apart from the page so that a test never replays what the page asks.
     Placement is a test taken before the page.
2. *The node's try questions.* The learner would meet the same question again on the page, with its
   answer already given, and a landed node may have none. Rejected.
3. *Try questions when there is no pool.* A second path for a case landing already prevents.
   Rejected.

- **Which one:** the pool question this learner has answered least often, by their log, then the
  first in the pool's order. Taking placement again asks something new.
- **A stop with no pool is not asked** and stays on the route. The page says so: *no question yet*.

### P2. Which stop is asked next

This answers W13's first open question. The stops that can be asked are the route's, without its
goals and without any stop already settled in this placement.

- **A right answer** makes that stop known, and the weaver drops it and everything only it needed.
- **"I don't know this yet", or a wrong answer,** settles that stop and **every stop that needs
  it**: they stay and are not asked. A *need* is what understanding the claim requires, so someone
  without *k-mers* is not asked about *Mapping reads to a reference*. Nothing is recorded for the
  stops not asked.
- **With no hint, ask from the bottom:** the lowest level first, then the stop with the fewest needs
  beneath it, then route order.
- **With a hint** (P3), while any stop at or below the hinted level can be asked, ask the one whose
  right answer would drop the most. Then carry on from the bottom.

Simulated on the 17-stop Salmon fixture route, for a learner who knows every stop up to a level,
supposing every stop has a pool. Each cell is the number of questions asked:

| The learner knows | Route after | No hint | A hint that fits | One question for every stop |
|---|---|---|---|---|
| nothing | 17 | 2 | – | 16 |
| First steps | 12 | 10 | 10 | 16 |
| up to Foundations | 6 | 14 | 9 | 16 |
| up to Introductory | 2 | 16 | 7 | 16 |
| everything but the goal | 1 | 16 | 6 | 16 |

The order changes the number of questions, never the route reached. A hint that is too high costs
questions: a learner who knows nothing but hints *Foundations* is asked 9 instead of 2.

Rejected:

- *Every stop, in route order.* 16 questions whoever you are.
- *Always halve what is left.* It asks an expert 7, but a beginner 11, and nearly all of those end
  in "I don't know this yet". A beginner's first minute matters more.
- *Two questions before dropping a stop.* Safer against a lucky guess, and twice as long. A guess
  costs little: the page is one link away, with *I've forgotten this* on it. Self-tests, which do
  confirm, ask two (T7.1).

### P3. "You told us" is a level, picked from a list

**Expect to know already: Nothing yet · First steps · Foundations · Introductory …**, up to the
highest level among the stops that can be asked. It sits above the first question, is optional, and
can be changed at any time.

- The tutor spec's example is a typed "a biology degree" (T10.1). Reading that needs a model, which
  would be a new declared site (invariant 7), or a table of degrees, which would be guesswork. The
  content levels already exist and learners already see them on every route (*my call*).
- The hint lives in the URL (`hint=foundations`). It is not evidence, is not sent to the server, and
  is not stored, because the learner has no level (T10.1).

### P4. What is recorded

Each goes in the evidence log (M8.2) as it happens:

| The learner | Entries |
|---|---|
| answers right | `answer` (`right: true`), then `known` with **`source: "placement"`** |
| answers wrong | `answer` (`right: false`), with the misconception the chosen option names |
| says "I don't know this yet" | a new kind, **`unsure`**: `{ check }` |

- `check` is the exam question's id. It cannot collide with a try question's: CS0811 refuses an id
  used in both pools. So placement's answers never count towards passing the page's checks.
- **`unsure` is written as `v: 2`**, because M8.2 D1 makes a new kind a new version. Recording it as
  a wrong answer would lose a difference that review and self-tests can use, for good.
- `placement` is a new value of an existing field, so it stays `v: 1`. `known.ts` does not read the
  source, so its rule is unchanged.
- The server accepts both, with no migration: `kind` is text and the rest is `payload`.

### P5. The API

- **`StopOut.exam: int`**, the size of the stop's pool, so that the page knows which stops can be
  asked. It costs `/api/routes` one query.
- **`GET /api/nodes/{id}/exam`**, no sign-in: the node's pool as `ExamQuestionOut`, and the figures
  and images its stems and options place. 404 (CA0002) for a miss; an empty list for no pool.
  - It sends answers and rationales, and the browser grades with `grading.ts`. Exam answers are not
    a secret in v1 (M4E.6). `QuestionOut`'s docstring still says they never leave the server; this
    part corrects it.
  - A figure only an exam question places still stays out of `/api/nodes/{id}` (#411).
- **Requests:** one pool per stop asked, fetched ahead while the learner reads the question before
  it, and one route after a right answer. "I don't know this yet" asks for no new route.
- *One endpoint that picks the next question* was rejected: a round trip per answer, and the server
  would need the learner's evidence, which signed-out learners never send.
- *Every pool with the route* was rejected: up to 40 questions and their figures for each stop, to
  use one.

### P6. The rule and the page

- **`apps/web/src/placement/next.ts`**, pure: `next(route, settled, hint)` gives the stop to ask, or
  none. It walks `RouteOut`'s `needed_by` links **only to choose a question**. The route shown is
  always the weaver's answer.
- **`/placement?goal=…&known=…&hint=…`**, with W6.1's focused bar: close, and progress.
  - The question is drawn by `TestQuestion`, with no hints, no right or wrong verdict and no
    rationale. The route getting shorter is the only feedback.
  - The side panel lists the stops the route began with: *you know this · dropped*, *no longer
    needed* (only a known stop needed it: the learner was not asked, so it is not called known),
    *asking now*, *not asked yet*, *stays on your route*, *no question yet*.
  - Progress reads *Question 4 · at most 6 more*. The board's "about 3 min left" goes: nothing
    measures it.
  - **Finish** shows the route before and after in stops and time, and *Go to your route*. Closing
    early goes to the same route.
- **Settled stops live in the page's memory.** A reload keeps every dropped stop, which the log
  holds, and may ask a kept one again, with another question. Storing a session for at most 16
  questions was rejected (*my call*).
- **The ways in:** *Place me first* on Start's preview, as its board draws it, and *Place me* on the
  Route page. Both are hidden when no stop can be asked. Start's line "usually removes 2–4 nodes"
  is dropped: nothing measured it.
- **Links carry only the URL's own `known`** (M8.2 D2).
- **Boards first:** Placement gains the level list, its finish, the new progress, and the light and
  dark versions; Route gains *Place me*. They are shown on the canvas before the page is built.

### P7. Fixtures

Of the route's 17 stops, only *TPM* has a pool, so placement could ask one question. **Eight more
fixture nodes get a pool** of four questions, spread over the levels and covering choice, number,
sequence and order. They are test data and never go to `comeni-code-content`. Four, as landing
asks: a smaller pool warns (CS0813), and the fixtures are held to no problems.

## How it is checked

- `next.ts`: each rule of P2, and the table above reproduced over the fixture route.
- A hint alone, at every level, leaves `known` empty: the *done when*, as a test.
- The endpoint: a miss, no pool, the figures of a stem and of an option, its query count, and that
  `/api/nodes/{id}` still leaves exam figures out.
- The evidence API accepts `unsure` at `v: 2`, refuses it at `v: 1`, and exports it.
- In a browser, signed out then signed in: a biologist's answers shorten the route, a reload keeps
  it, and a second browser shows it.

## Open, outside this part

- A placement history (L9) can be read from `source: "placement"` by date, but not by route. M8.8
  decides whether that is enough.
- M8.7 decides whether one right placement answer counts towards *confirmed*.
