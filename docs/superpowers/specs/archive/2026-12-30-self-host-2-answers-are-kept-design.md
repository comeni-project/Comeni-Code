# Self-hosting, part 2: answers are kept

Part 2 of nine (#626, under #624). It closes gaps 20, 21, 61 and what is left of 22 in
[the research](../../../notes/research/2026-12-30-self-hosting.md). **Approved by the operator, 2026-12-30.**

## Why

A learner's answers live in two places: their browser and the server. Today the browser remembers what it sent and never checks. If a lab restores last night's
backup, today's answers are gone from the server, the browser believes they are safe there, and it **deletes its own copy** as soon as the restore signs the learner out.
And an answer the server does not understand is refused, then marked as sent.

**Already done** (#622, #623): sends name their account; any date is taken; a date comes back as written; what is done last is last; credit does not cross between questions.

## Done when

- The server loses any set of answers, and the next page a learner opens signed in brings back every one their browser holds. Tried with the newest gone, some in the middle gone, and all gone.
- The same after a restore that signed everyone out, once they sign in again.
- An answer of a kind or version the server has never seen is kept, handed back as it was written, and blocks no other. A browser that cannot read it skips it.
- A browser whose clock is years wrong, in step with another, keeps the order things were done in.
- Signing out deletes a learner's answers from the browser only when the server is seen to hold them all.
- A learner with nothing new makes no request beyond today's.

**Non-goals:** the restore itself (8); telling an open tab that the app is newer (moved to 6, below); two people signed out on one browser (later).

## Decisions

**A1. Compare, don't remember.** Both sides work out one **fingerprint** of the answers they hold for an account: the ids, as 128-bit numbers, combined with exclusive or, written as 32
hex digits. Order does not matter, and no answer is ever changed or deleted alone, so the same ids mean the same log. `/api/me` sends it in place of `evidence_seq`;
so do the answers to a send and a fetch. One file of cases, `tests/fixtures/evidence-fingerprints.json`, is read by both languages' tests.

*Cost, measured in our Postgres:* under 2 ms for a usual log, 5 ms for 10,000 answers, 23 ms for 50,000. In a browser, 28 ms for 50,000.

**A2. Bringing the two in step** has one path, in `reconcile`:

1. Equal: stop. This is nearly every page.
2. Send what is not marked sent, and fetch what is newer than the last seen. Equal now: stop. This is the everyday case, another device or a new answer.
3. Still different, with nothing left to send: the server is not what it was. Fetch its whole log. What it holds is marked sent, what it does not hold is marked unsent, and that is sent.

Step 3 costs one full read for each browser after a restore. If it does not end equal, the tab does not repeat it until the server's fingerprint changes. *Sent* now means *the server
was last seen to hold this*, and nothing is deleted on its word.

**A3. A browser deletes an account's answers in two cases:** *Sign out*, once a last send ends with equal fingerprints; and deleting the account. `dropSent` goes. A session that
merely ended hides them, as it hides unsent ones today, and signing in shows them again.
*Cost:* on a shared computer, someone who never presses *Sign out* leaves their answers in that browser's storage, on no page. Today only unsent ones stay.

**A4. The server keeps what it is given.** An entry is an object with a UUID for its `id`, at most 16 KB. Anything else refuses the batch (CA0115): our browser never writes such a thing, so
it is a fault in a program, not in an answer. The seven Python classes that describe each kind go, and so do the columns `at`, `node` and `kind`, which nothing reads. The entry is stored as
JSON text, as the index's documents are, so it comes back with every field and value it had. A migration turns today's rows into text.

**A5. The browser reads what it understands.** One function, `readable`, checks each entry as the log is read from the store, and leaves out what it does not know. It hides, never deletes: a
newer app may read it. The kinds and versions are then said once, in `log.ts`.

**A6. The browser's store never changes version.** Raising it locks older tabs out, and going back to an older release would hide every answer. New fields need no new version; anything more
is a second store beside this one. A test holds the version at 1.

**Moved to part 6:** offering a reload when the app is newer. It needs a release to have a name, which part 6 gives it, and its *done when* already covers an open tab.

## How it is proved

- **Shared cases** for the fingerprint: none, one, several, and the same several in another order.
- **Browser tests** of `reconcile` against a server that lost its newest answers, some in the middle, or all; one that gained some; one that refuses; one that never agrees (step 3 runs once).
- **API tests:** an unknown kind kept and handed back with every value; 101 entries, an id that is not one, and one over 16 KB refused; the fingerprint after sends, resends and deletion.
- **The real stack, in a browser, once:** answer, back up, answer more, restore, sign in, and count.

## Rejected

- **Sending everything again after a restore.** The browser would need to be told there was one, and a restore by any other tool would not tell it.
- **A restore counter on the server.** The same fault: it works only when our own script does the restoring.
- **Keeping the checks and storing what fails them with a mark.** Two paths for one entry, and nothing would read the mark.
- **A tree of fingerprints, to find the differing part.** It saves one read of a small log, once per restore.
- **Correcting dates on the server.** Two devices could then disagree about the order (#615).

## Risks

- **The server no longer notices when our own browser writes nonsense.** The shared cases of what the browser writes stay, and `readable` is tested on them.
- **Two devices that are both offline** are still ordered by their own clocks (#539). Nothing can know better.
- **A signed-in person can store what they like**, up to 16 KB an entry and 60 batches a minute. The rate limit is as today; the size limit is new.

**Found by the review of the build, and accepted:**
- **Two tabs, one signing out while the other is part-way through a fetch:** what that fetch brings lands after the deletion. It stays hidden in the browser, on no page, until the next sign-out.
- **An answer held under two accounts in one browser** never lets the second one agree, so each new answer costs a full read. Only the fault mended in #622 could make one.
- **Going back to the older server** needs a backup from before the migration. Part 9 upgrades into a new database, so the old one is still there.
- **An account made after the backup** is gone after a restore. Signing up again makes a new account, and the answers in the browser stay under the old one, hidden. A question for part 8.

## What this changes in older decisions

M8.2 D4 has the server validate each kind, and D5 deletes sent answers at any sign-in and compares by `evidence_seq`. This spec replaces all three.
