# 2026-12-29 · The second audit's part 6b: the older Studio pages

Branch `refactor/studio-pages`, stacked on 6a (#604). [Spec](../../superpowers/specs/2026-12-29-web-access-design.md),
D6.

## Done

Each page's changes go through fetchers in `api/` and `useMutation`, so busy state and errors are React Query's.
Each page is split into its parts, every file at about 300 lines or fewer. Where state was copied in by an effect,
or reset by hand in several places, a part is keyed instead.

| Page | Before | After |
| --- | --- | --- |
| Tracks | 274 lines; review, refresh and publish by hand; the editor reset by an effect | `TextReview` keyed by its text and version |
| Skeletons | 363 lines | `NewOutline`, `ImportView` (keyed by import) and `StubCard`; the sources come from the vocabulary (`SKELETON_SOURCES`) |
| Implementing | 371 lines | `WorkList`, `TeamPanel`, `StartWriting` (keyed by request, starting from its stub); one mutation key for the page's busy state |
| Requests | 545 lines | `RequestFilters`, `RequestTable`, `RequestDetail` (regrouping) and `DecisionPanel`; the decision being written is one object (`useDecisionDraft`), and what may be decided and what is sent are pure functions (`decision.ts`) |
| The assistant | 270 lines | `Conversation`; a turn and a start are mutations |
| Draft AI | 595 lines | `AskForm`, `ProposalView`, `proposal.ts`; ask, keep and discard are mutations; the copy check is a query of its digest, where an effect, a guard ref and a "still mounted" ref were |

New tests (each also passes on the page before, so behaviour is kept):
- Skeletons: importing an outline.
- Implementing: assigning, and starting (refused, the form stays).
- Requests: merging from a suggestion, and assigning a region (refused).
- The assistant: a refused message stays to send again, and a refused start says why.

## Rulings

- **A refusal shows by the part that made it** (the start form, the team panel, the regroup button, the
  import view) rather than at the top of the page. Where the page had one error, each part now has its own.
- **The outline sources follow the page's order** (OpenStax first). The server's `SOURCES` was reordered to
  match; no column or answer changes.
- **`DraftAI.tsx` is 317 lines.** What is left is the panel's state and its mutations, which belong together.

## Visible changes

None. Requests, Implementing, Skeletons, Tracks, the assistant and a draft's workbench were shot at 1440 in light
and dark before and after, and are identical.

## Next

Part 7: the guards' remaining holes, and N5's missing cases (#597).
