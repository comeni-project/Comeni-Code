# 2026-12-03: M8.1's final review

## Where things stand

- **A fresh review of the whole branch found no critical issues and three important ones; all
  three are fixed, each test first.**
- **Checks:** with CI's `env:`, `uv run pytest` passes (2,078); `npm test` passes (1,000).

## What changed

- **`2e7676c` — GitHub sign-up keeps only the address GitHub verified.**
  - allauth stored every address GitHub lists, unverified ones too, and a reset then verified
    them all.
  - A reset now verifies only the account's own address.
- **`bccfbd8` — deleting needs a real recent sign-in, by any method.**
  - This **corrects** the build entry's decision to accept allauth's waiver for accounts without
    a password: Code reads the last sign-in record itself.
- **`9064ed8` — the web side of both fixes.**
  - After an expired code, or after its tries run out, allauth answers 409 to both confirm and
    resend. The code step says so and leads back to sign-in, which mails a fresh code.
  - A GitHub-only account re-signs in through GitHub to delete.

## Decisions made, and why

- **Six minors are deferred** (to the deferred issue for M8):
  - the session's age confirmation never expires;
  - the pruning race;
  - roles and deactivation can still be set on an anonymised account;
  - three that the one-address fix resolves in effect.

## What is next

As in the build entry: the operator merges the PR; then M8.2.
