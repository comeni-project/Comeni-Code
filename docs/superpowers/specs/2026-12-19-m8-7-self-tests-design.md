# M8.7 — Self-tests (L13)

Part of M8 (#523, this part #530). **Approved by the operator, 2026-12-19**, with the calls
marked *my call*.

## Why

A topic becomes *known* when its page's checks are passed, or on two right placement answers. Neither
says it stuck. A self-test asks again later, across topics, with no help, and what it shows changes the
route (tutor spec T7.1). It is v1's mastery system.

## Goals

- A learner tests what they have done, or the whole route, in one sitting or several.
- Each topic gets a result of its own, and the route follows it.
- The right answers, and why, are there afterwards for whoever wants them.

*Done when:* an exam over *what I've done so far* is built, graded, and its results change what the route
shows.

**Non-goals:** spaced practice (#528) and step backs (#527), both skipped for v1; a test from Home (M8.8);
a test that follows a learner to another device half done.

**Anti-goals:** a grade, a percentage or a pass mark; a timer; any reminder to take a test; a sign during
the test of how it is going.

## Decisions

### S1. What is tested

- **Two scopes:** *What I've done so far* (the route's topics the learner knows) and *The whole route*
  (its goals included). The first is hidden when nothing is known yet.
- **Three lengths: 10, 20 or 30 questions.** Minutes were dropped: nobody has measured how long a question
  takes. A length the scope cannot fill is not offered; a scope too small for 10 offers all it has.
- **A topic with fewer than four exam questions is not counted or asked** (CS0813).
- *One line of the route* (T7.1) was dropped (*my call*): a learner does not think in our regions, and the
  choice would need a second one under it.

### S2. How a test is put together

Pure, in the browser, from the scope, the learner's log and a seed:

1. **Topics:** shaky ones first, then those tested longest ago or never; ties broken by the seed. As many
   as give **at least two questions each**.
2. **Questions:** two a topic, and up to four when the scope has few topics. Within a topic, those this
   learner has answered least often come first.
3. **Order:** mixed, and no topic twice in a row when that can be avoided.

The same scope, log and seed give the same test. The seed also draws the varied questions (M8.6).

### S3. Taking it

- **One question a page:** the question, *I don't know* and *Next*. The topic is not named, since naming it
  is a hint (W4.1). No verdict until the end.
- **Closing keeps the place.** The test is saved in this browser as it goes, and Route's button reads
  *Continue your test*. One unfinished test a route; starting another, from the
  ⋯ menu, replaces it.
- It is kept per account and goes when the account signs out, as the log does (M8.2).
- Two tabs on one test: the one left behind takes the other's place and records nothing.
- At sign-in, a test begun signed out is kept unless the account has one to go on with: an unfinished
  test over a finished one, then the later.
- If the content changed meanwhile, a question that is gone is skipped.

### S4. Results

| Result | When | What happens |
|---|---|---|
| **solid** | every answer right | the topic becomes known, or stays so |
| **shaky** | some right | nothing changes; it comes first in the next test |
| **not yet** | a third right or fewer | it stops being known, and is back on the route, alone (#549) |

- *I don't know* counts as not right. A topic always has at least two answers, so one question never
  decides; one left with a single answer, because its content changed, gets no result.
- **The page is one list, worst first.** Opening a topic shows its questions, the learner's answers, the
  right ones and why, and a link to the topic. Then *Go to your route* and *Test again*.
- **It is a list and not a map** (*my call*; T7.1 asked for both). The route itself shows the change, one
  click away, and drawing it twice was most of the old board.
- T7.1's word *confirmed* becomes *solid* for the learner. A test **abandoned for good changes nothing**
  but the log of what was answered.

- **A topic that comes back does so alone** (operator, #549). The route request also names what was
  forgotten; the weaver adds each such topic that the whole route has, and what was built on it stays
  known. *I've forgotten this* on a topic's page does the same. Bringing back everything built on it was
  rejected: one slip would undo up to 11 stops the learner had passed.

### S5. What is recorded

- Each answer, as it is given: `answer` or `unsure`, as placement records them.
- At the end, for each topic: **a new kind, `tested`**, `{ result: "solid" | "shaky" | "not-yet" }`, at
  `v: 3`. It is what S2 reads, and what Home and Your knowledge will (M8.8).
- And what it changes: `known` with `source: "self-test"`, or `forgotten`. The rule for *known* stays as it
  is, in one place.

### S6. The API

- **`GET /api/exam?node=…&node=…&seed=…`**, no sign-in: the pools of up to 15 topics in one answer, each
  as `GET /api/nodes/{id}/exam` gives it. A topic that is gone is left out.
- One request a test, where one a topic would be up to 15. Nothing about the learner is sent.
- Grading is the browser's, by the rule every question uses. Exam answers are not a secret in v1 (M4E.6).

### S7. The way in

- **Route's header** has *Test yourself*, and a **⋯ menu** with *Skip what I know* and *Change goal*, which
  are used once.
- `/test?goal=…&known=…`, with the focused bar of placement. The bar, the question and its buttons are
  placement's own components, shared.

## How it is checked

- Assembly: the same test from the same seed; at least two a topic, at most four; shaky first; least
  answered first; no topic twice in a row; each length the scope can and cannot fill.
- Results: every split of two, three and four answers; `known` and `forgotten` only where S4 says.
- Stopping: a reload and a return continue at the same question, with the same drawing; signing out takes it.
- In a browser: a test over what is known, one topic failed, and the route showing it again.

## Open, outside this part


- Whether an institution would want supervised, secret exams is a spec of its own (M4E.6).
