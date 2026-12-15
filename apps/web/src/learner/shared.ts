// The tab's one evidence store, opened on first use (M8.2 D3).
import { openStore, type Store } from "./store";

let opening: Promise<Store> | null = null;

export function learnerStore(): Promise<Store> {
  opening ??= openStore();
  return opening;
}

/** Open afresh on next use: between tests, which each start with an empty store. */
export function resetLearnerStore(): void {
  opening = null;
}
