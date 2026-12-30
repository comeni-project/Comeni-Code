# Self-hosting part 2, built: answers are kept

#626, by its spec and plan. A browser and the server compare what they hold, so a restored backup loses no answer that any browser still has.

- **One fingerprint** of an account's answer ids, worked out in Postgres and in the browser from the same shared cases, replaces `evidence_seq`.
- **`reconcile` is the one path**: exchange what is new, and only if the two still differ read the whole log.
- **The server keeps an entry whole** and reads only its `id`. The browser leaves out what it cannot read (`readable`).
- **Only *Sign out* deletes answers**, once the two agree. It waits at most five seconds.

**Tried for real**, in Chrome against Postgres: answer two, `pg_dump`, answer two more, restore, and end every session. The server held two;
after signing in, four on both sides. In step, a page asks for no answers. The app ran from its development servers, not the Compose images.

**A fresh review** found one regression, fixed test-first: *Sign out* in a tab still showing an account that had left took what was answered signed out
since. Only a fresh `/api/me` adopts now. Also fixed: a second restore to the same point in one tab, and times that are not ISO. What was accepted is
in the spec's risks. For part 8: an account made after the backup is a new account after a restore, and its answers stay hidden.
