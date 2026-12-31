// The tab's one evidence store, opened on first use (M8.2 D3).
import { heldInTab } from "./sitting";
import { openStore, type Store } from "./store";

let opening: Promise<Store> | null = null;

export function learnerStore(): Promise<Store> {
  opening ??= openStore();
  return opening;
}

/** Whether everything the learner did here outlives this page. */
export const keptHere = async (): Promise<boolean> =>
  !heldInTab() && (await (await learnerStore()).lasting());

/** Open afresh on next use: between tests, which each start with an empty store. */
export function resetLearnerStore(): void {
  opening = null;
}
