// Keeping the browser's log and the account's in step (M8.2 D5): one reconciler, run whenever who
// is signed in changes or the server says it holds newer entries, and `flush`, which only sends.
import type { Entry } from "./log";
import type { Store, Stored } from "./store";

export const BATCH = 100;

/** The server refused the batch for one entry, at `index` (CA0115). That entry is not sent again;
 * it stays in this browser's log, and the rest go up without it (final review). */
export class RefusedEntry extends Error {
  readonly index: number;

  constructor(index: number) {
    super(`entry ${index} is not evidence the server keeps`);
    this.name = "RefusedEntry";
    this.index = index;
  }
}

/** The two calls sync makes; `evidence.ts` makes them over HTTP. Each names the account it is for:
 * another tab may have signed someone else in, and the cookie alone would file one person's answers
 * under another. The server refuses that (CA0117), and the entries stay unsent. */
export interface EvidenceApi {
  send(account: string, entries: Entry[], keepalive?: boolean): Promise<{ seq: number | null }>;
  fetch(account: string, after: number): Promise<{ entries: Entry[]; next: number | null }>;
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
    let batch = unsent.slice(from, from + BATCH);
    while (batch.length > 0) {
      try {
        await api.send(owner, batch.map(written), keepalive);
        break;
      } catch (error) {
        if (!(error instanceof RefusedEntry)) return false;
        const refused = batch[error.index];
        if (refused === undefined) return false;
        // Given up on: marked sent so it is never resent, and the batch goes again without it.
        await store.markSent([refused.id]);
        batch = batch.filter((entry) => entry !== refused);
      }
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
          const page = await api.fetch(owner, after);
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
