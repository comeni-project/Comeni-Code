# M8.3 — Placement (L2)

Part of M8 (#523, this part #526). **Approved by the operator, 2026-12-18**, then revised
the same day on their review of the boards: one question could not settle a topic, and the screens
said too much (P2, P3, P6).

## Why

A route to *Salmon* is 17 stops, and it starts at *DNA and genes*. A biologist already knows the
first four. Today the only way to say so is to open each page and pass its checks, or to edit the
URL. Placement (W6.2 L2, tutor spec T3) asks a few questions before the route starts, and drops what
the learner shows they know.

## Goals

- From Start or the Route page, a learner answers a few questions and the route shortens as they
  answer.
- A stop is dropped **only by two right answers**. "I don't know" keeps it.
- **What they say they already know** changes which questions come first, and never marks a node
  known.
- It works signed out, and can be left at any point with everything answered so far kept.

*Done when:* placement on the Salmon fixtures drops known stops, and never marks one from the
level they chose alone.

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
  first in the pool's order. A topic's next question, and placement taken again, ask something new.
- **A stop with fewer than three questions is not asked** and stays on the route: settling a topic
  can take three (P2).

### P2. How a stop is settled, and which is asked next

**Best of three.** A topic's questions come one after another until it is settled:

- **two right answers**: the stop is known, and the weaver drops it and everything only it needed;
- **two wrong answers, or "I don't know" once**: the stop stays, and so does **every stop that needs
  it**, unasked. A *need* is what understanding the claim requires, so someone without *k-mers* is
  not asked about *Mapping reads to a reference*. Nothing is recorded for the stops not asked.

One question per topic was the first version. The operator found it odd, and it was: a lucky guess
dropped a topic, and a slip kept one. Two right answers is also what a self-test asks before it says
*confirmed* (T7.1).

**Which stop comes next** (W13's first open question). The stops that can be asked are the route's,
without its goals and without any already settled.

- Take the level the learner said they know (P3), or the lowest level left to ask if that is higher.
- Among the stops at or below it, ask the one whose removal would drop the most of those still
  to ask; ties by route order.

Simulated on the 17-stop Salmon fixture route, for a learner who knows every stop up to a level and
says "I don't know" to the rest, supposing every stop can be asked:

| The learner knows | Route after | Topics asked | Questions, saying so | Questions, saying *First steps* |
|---|---|---|---|---|
| First steps | 12 | 11 | 16 | 16 |
| up to Foundations | 6 | 10 | 17 | 23 |
| up to Introductory | 2 | 7 | 13 | 29 |
| everything but the goal | 1 | 6 | 12 | 30 |

Because saying so matters this much, it is the first screen and not an option in a menu. The order
changes the number of questions, never the route reached.

Rejected:

- *Every stop, in route order.* At least 16 questions whoever you are.
- *Always halve what is left, asking nobody what they know.* Someone who knows only First steps is
  asked 13 topics instead of 11, mostly to say "I don't know".

### P3. What the learner already knows is one choice, made first

The first screen asks ***What do you already know?***: *I'm new to this*, then each content level on
the route that has a stop to ask, **named with up to three of its topics** (*Foundations: k-mers,
Likelihood, Transcripts and isoforms*), so nobody has to know what our levels mean.

- The tutor spec's example is a typed "a biology degree" (T10.1). Reading that needs a model, which
  would be a new declared site (invariant 7), or a table of degrees, which would be guesswork.
- ***I'm new to this* goes straight to the route.** Someone who just said so is not quizzed.
- The choice lives in the URL (`level=foundations`), so Back returns to it. It is not evidence, is not sent to the server, and is not stored, because the
  learner has no level (T10.1).

### P4. What is recorded

Each goes in the evidence log (M8.2) as it happens:

| The learner | Entries |
|---|---|
| answers right | `answer` (`right: true`); the second for a topic adds `known` with **`source: "placement"`** |
| answers wrong | `answer` (`right: false`), with the misconception the chosen option names |
| says "I don't know" | a new kind, **`unsure`**: `{ check }` |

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
- **Requests:** one pool per stop asked, and the pool of the stop asked next if this one is kept,
  fetched while the learner reads (it goes unused when the topic turns out known), and one route after a topic is dropped. Nothing else asks for a route.
- *One endpoint that picks the next question* was rejected: a round trip per answer, and the server
  would need the learner's evidence, which signed-out learners never send.
- *Every pool with the route* was rejected: up to 40 questions and their figures for each stop, to
  use one.

### P6. The rule and the page

- **`apps/web/src/placement/next.ts`**, pure: which stop to ask, and whether a topic is settled. It
  walks `RouteOut`'s `needed_by` links **only to choose a question**. The route shown is always the
  weaver's answer.
- **`/placement?goal=…&known=…&level=…`**, four states, each with one job:
  1. *What do you already know?* (P3) and *Continue*.
  2. **A question**: the topic's name, the question, the answers, *I don't know* and *Check*. Nothing
     else is in the page.
  3. **Finished**: *12 stops to go*, *5 skipped · about 2 h 16 min*, and *Go to your route*.
  4. Nothing to ask: one sentence and *Go to your route*.
- **The bar** holds close, the goal's name, how much of the route is settled as a thin unnumbered
  line, and a **stops menu** (*13 stops*). The menu lists the route as it began: a known stop struck
  through with a check, a stop only a known one needed struck through without one, and the one being
  asked marked. Screen readers hear *known*, *not needed* and *asking now*.
- **A number is read as people type it**: `0.8`, `0,8`, `1,000,000`. Where a comma could be either,
  either reading may be right. Enter checks an answer.
- **No sentence on the page explains the rules**, and an answer gets no verdict: the stop count in
  the bar moves, or it does not.
- **The stops settled so far live in the page's memory.** A reload keeps every dropped stop, which
  the log holds, and may ask a kept one again, with other questions.
- **The way in is called *Skip what I know***, on Start's preview and on the Route page, and is hidden
  when no stop can be asked. "Placement" is our word and appears nowhere a learner reads. Start's
  line about what placement does is dropped.
- **Links carry only the URL's own `known`** (M8.2 D2).
- **Boards first:** `PlacementStart`, `Placement`, `PlacementMenu`, `PlacementDone`, `PlacementDark`,
  and the way in on Start and Route.

### P7. Fixtures

Of the route's 17 stops, only *TPM* has a pool, so placement could ask about one topic. **Eight more
fixture nodes get a pool** of four questions, spread over the levels and covering choice, number,
sequence and order. They are test data and never go to `comeni-code-content`. Four, as landing
asks: a smaller pool warns (CS0813), and the fixtures are held to no problems.

## How it is checked

- `next.ts`: each rule of P2, and the table above reproduced over the fixture route.
- Choosing a level, any level, leaves `known` empty: the *done when*, as a test.
- The endpoint: a miss, no pool, the figures of a stem and of an option, its query count, and that
  `/api/nodes/{id}` still leaves exam figures out.
- The evidence API accepts `unsure` at `v: 2`, refuses it at `v: 1`, and exports it.
- In a browser, signed out then signed in: a biologist's answers shorten the route, a reload keeps
  it, and a second browser shows it.

## Open, outside this part

- A placement history (L9) can be read from `source: "placement"` by date, but not by route. M8.8
  decides whether that is enough.
- M8.7 decides whether placement's two right answers count as *confirmed*.
