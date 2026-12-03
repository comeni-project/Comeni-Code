# M7 review decisions: shared route text, and asking again after a decline

The fresh review of M7 filed three protocol findings: #505, #506 and #507. The operator decided
them on 2026-12-03. The operator's rule for the two invariants involved: an invariant written
before the building may be changed or removed when it is stale and the product is better without
it. This spec records each choice and the alternatives rejected. It amends invariant 8 and the
M7.4 and M7.2 part specs (`2026-11-16-m7-connecting-text-design.md`,
`2026-11-16-m7-requests-design.md`).

## D1. Connecting text is shared per set of goals, and made when a learner first asks (#506)

**The finding.** A route page POSTs `/api/routes/text` when it opens. That call may start a model
generation, which invariant 8 did not allow. A bundle's fingerprint held the learner's *known*
nodes, so:
- each learner's progress made a new bundle and a new model call;
- a reviewed bundle (always built with nothing known) matched almost no learner's page.

**The decision.**
- **A bundle is keyed on its goals alone.** It snapshots the full route to those goals, with
  nothing known: its stops, their claims and its digest. One bundle serves every learner with
  those goals.
- **The request carries goals only.** `known` is never sent, so no learner's state is stored.
- **The page shows the texts for its own stops.** A learner's route with known nodes is a part of
  the full route, because *known topics end the walk*. The page shows the introduction, each
  stop's *why*, and every bridge whose two stops are consecutive on its own route.
- **Generation stays as it is:** one bounded job per bundle, started by the first page that asks,
  under M7.4's limits and the 2026-12-03 retry rules (#502, #503).
- **Unreviewed text keeps its label**, and a reviewed track's approved text now reaches every
  learner with those goals.

**Invariant 8 becomes:** *Learners never chat in v1. Learner-facing model calls are goal
suggestion and connecting text, each capped, and the page is whole without them: plain search
instead of suggestions, no connecting text instead of text. Connecting text is made once per set
of goals, shared by every learner, and carries no learner's state.*

**Rejected:**
- *(a) Generation only from Studio, so learners see reviewed tracks alone.* Every route nobody
  has reviewed would show no text, and new content would wait on a reviewer before its routes
  read as a course.
- *(c) Keep per-learner bundles and record an exception.* That is a model call per learner per
  step of progress, and reviewed text would never be what learners see.

## D2. Reviewers see route snapshots, never a learner (#507)

D1 settles it: a bundle holds goals and the woven route, with no known nodes, receipt or account.
What S9 lists is a route, not a learner. **Invariant 9 stands unchanged.**

**Rejected:**
- *Remove or narrow invariant 9.* After D1 nothing needs it changed, and the rule still guards
  S11's quality views.
- *Hide `known` in S9 but keep storing it.* The data would still be there, tied to a route.

## D3. A new ask after a decline opens a fresh request, found by a better key (#505)

**The finding.** Intake grouped by a key unique across every request, declined ones included. A
later ask with the same title joined the declined request, and its receipt said *declined* at once,
with the old reason. Declined is terminal, so the topic could never come back.

**The decision.**
- **The grouping key, v2.** Take the title, NFKC-normalised and casefolded. Strip accents.
  Drop apostrophes, turn every other run of punctuation or symbols into a space, and collapse
  whitespace. The key is
  SHA-256 of `"v2:"` plus that text. So "Why don't my reads map?" and "why dont my reads map" share
  a key, and "Café" and "cafe" do too.
- **The key is unique only among requests that are not declined** (a partial unique constraint).
  A merged request keeps its key: a later asker joins it and is pointed at the node or request it
  went into. An accepted or implementing request keeps its key too: a later asker joins it and sees
  its progress.
- **A new ask for a declined title opens a fresh request.** Its `earlier` field links to the most
  recent declined request with the same key. S7 shows that request's decision and reason, so
  triage sees the history and the new demand.
- **Existing keys are recomputed** by a data migration. Where two live requests now share a key,
  the earliest keeps it, and the others keep no key; a person may merge them.

**Rejected:**
- *Sorting words or stemming in the key.* Distinct questions ("reads to genes", "genes to reads")
  would merge. Fuzzy grouping is the model's advisory job (M7.2), which a person confirms.
- *A declined request takes new demand and a person reopens it.* The decline stops meaning
  anything, and every later asker gets someone else's reason.
- *A decline that lapses after a set time.* That is an arbitrary clock, and it still answers
  askers inside the window with a stale reason.
