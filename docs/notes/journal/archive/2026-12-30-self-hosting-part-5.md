# 2026-12-30: self-hosting part 5, accounts an operator runs

Part 5 of #624 (#629), spec A1–A9. Built natively from its plan, test-first.

## What was built

- **`accounts/people.py`**, the one writer of who has a role and who may sign in: add, password link, change role,
  deactivate, reactivate, remove. Each act takes one lock, asks again whether its operator still is one, and keeps a row
  saying who did it. Invites, Team and `invite_operator` are gone; `createsuperuser` makes the first operator.
- **One password link**, made by an operator or mailed: once, three days, ended by a newer one, by any change to the
  account, and when the operator who made it stops being one. Its secret is after the `#`, so no log sees it.
- **`site.py`** says what a site is: lessons written, sign-up open (`CODE_SIGN_UP`), mail sent. `/api/me` carries it.
- **People** in Studio, *Set your password*, and sign-up pages that say whom to ask where sign-up is closed.

## What was tried for real

A browser on a scratch site with sign-up closed and no mail: from `createsuperuser` to a person added, their password set
and forgotten and set again, a role changed, the account stopped, back and removed. `ops/address/check.sh` with sign-up
closed. 5,000 accounts: two queries, under 25 ms.

## What was learnt

- Two Ninja schemas of one name silently become one: accounts' `SiteOut` had replaced the AI page's. A test refuses it.
- **The fresh review** found two defects that would have hurt a lab. An operator made with a capital letter in their
  address could never sign in (#653). A sign-up removed while its code was awaited came back when the code was typed, and
  held its address for good. Also fixed: arrow keys saved every role they passed, so a role now asks first; a failed
  re-check took away the form someone was typing in; a rename could put a deleted name back (#654); a menu stayed open
  (#655); NUL in any text was a 500 (#656).
- A test that a query's failure does not hide the form passed on the broken page: the observer hears a moment later.

## Left

- Joining GitHub to an account that exists is refused until it is designed (#650).
