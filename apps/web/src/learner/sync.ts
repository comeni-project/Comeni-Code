// Keeping the browser's log and the account's in step (M8.2 D5): one reconciler, run whenever who
// is signed in changes or the server says it holds newer entries, and `flush`, which only sends.
import type { Entry } from "./log";
import type { Store, Stored } from "./store";

export const BATCH = 100;

/** The two calls sync makes; `api/evidence.ts` makes them over HTTP. */
export interface EvidenceApi {
  send(entries: Entry[], keepalive?: boolean): Promise<{ seq: number | null }>;
  fetch(after: number): Promise<{ entries: Entry[]; next: number | null }>;
}

/** The entry as written: the store's owner and sent marks stay in the store. */
function written({ owner: _owner, sent: _sent, ...entry }: Stored): Entry {
  return entry as Entry;
}

/** Send `owner`'s unsent entries, oldest first, a batch at a time; each acknowledged batch is
 * marked sent. True when nothing is left to send; a failure leaves the rest for next time. */
export async function flush(
  store: Store,
  owner: string,
  api: EvidenceApi,
  keepalive = false,
): Promise<boolean> {
  const unsent = (await store.owned(owner))
    .filter((entry) => !entry.sent)
    .sort((a, b) => (a.at === b.at ? (a.id < b.id ? -1 : 1) : a.at < b.at ? -1 : 1));
  for (let from = 0; from < unsent.length; from += BATCH) {
    const batch = unsent.slice(from, from + BATCH);
    try {
      await api.send(batch.map(written), keepalive);
    } catch {
      return false;
    }
    await store.markSent(batch.map((entry) => entry.id));
  }
  return true;
}

/** Bring the store in step for whoever is signed in now (`owner`, null signed out), given the
 * account's highest seq on the server. A page reads only `owner`'s entries; another account's
 * unsent entries stay hidden until it signs in here again. */
export async function reconcile(
  store: Store,
  owner: string | null,
  serverSeq: number | null,
  api: EvidenceApi,
): Promise<void> {
  if (owner !== null) {
    await store.adopt(owner);
    await flush(store, owner, api);
    const seen = await store.seen(owner);
    if (serverSeq !== null && serverSeq > seen) {
      try {
        let after: number | null = seen;
        while (after !== null) {
          const page = await api.fetch(after);
          await store.add(page.entries.map((entry) => ({ ...entry, owner, sent: true })));
          after = page.next;
        }
        await store.setSeen(owner, serverSeq);
      } catch {
        // Offline: the next reconcile asks again from the same place.
      }
    }
  }
  await store.dropSent(owner);
}
