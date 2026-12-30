// Keeping the browser's log and the account's in step (M8.2 D5; self-hosting part 2, A2). The two
// compare what they hold rather than remember what was sent, so whatever happened to either, a
// restored backup among it, they end holding every answer both had.
import { fingerprint } from "./fingerprint";
import type { Entry } from "./log";
import type { Store, Stored } from "./store";

export const BATCH = 100;

/** The two calls sync makes; `evidence.ts` makes them over HTTP. Each names the account it is for:
 * another tab may have signed someone else in, and the cookie alone would file one person's answers
 * under another. The server refuses that (CA0117), and the entries stay unsent. Each answers with
 * the fingerprint of what the account holds after it. */
export interface EvidenceApi {
  send(account: string, entries: Entry[], keepalive?: boolean): Promise<{ evidence: string }>;
  fetch(
    account: string,
    after: number,
  ): Promise<{ entries: Entry[]; seen: number; more: boolean; evidence: string }>;
}

/** The entry as written: the store's owner and sent marks stay in the store. */
function written({ owner: _owner, sent: _sent, ...entry }: Stored): Entry {
  return entry as Entry;
}

const printOf = (entries: readonly Stored[]) => fingerprint(entries.map((entry) => entry.id));

/** Send `owner`'s unsent entries, oldest first, a batch at a time, each marked sent once it is
 * acknowledged. The server's fingerprint after, or null with nothing to send; throws on a failure. */
async function send(
  store: Store,
  owner: string,
  api: EvidenceApi,
  keepalive = false,
): Promise<string | null> {
  const unsent = (await store.owned(owner))
    .filter((entry) => !entry.sent)
    .sort((a, b) => (a.at === b.at ? (a.id < b.id ? -1 : 1) : a.at < b.at ? -1 : 1));
  let there: string | null = null;
  for (let from = 0; from < unsent.length; from += BATCH) {
    const batch = unsent.slice(from, from + BATCH);
    there = (await api.send(owner, batch.map(written), keepalive)).evidence;
    await store.markSent(batch.map((entry) => entry.id));
  }
  return there;
}

/** Send what is unsent, and no more. False on a failure, which leaves the rest for next time. */
export async function flush(
  store: Store,
  owner: string,
  api: EvidenceApi,
  keepalive = false,
): Promise<boolean> {
  try {
    await send(store, owner, api, keepalive);
    return true;
  } catch {
    return false;
  }
}

/** Fetch what the server numbered after `from`, then send what is unsent: the server's fingerprint
 * after both. From 0 it is the server's whole log, so what is not in it is unsent, whatever was
 * believed before. */
async function exchange(
  store: Store,
  owner: string,
  from: number,
  api: EvidenceApi,
): Promise<string> {
  const held = new Set<string>();
  let after = from;
  let page: Awaited<ReturnType<EvidenceApi["fetch"]>>;
  do {
    page = await api.fetch(owner, after);
    await store.add(page.entries.map((entry) => ({ ...entry, owner, sent: true })));
    for (const entry of page.entries) held.add(entry.id);
    after = page.seen;
  } while (page.more);
  await store.setSeen(owner, after);
  if (from === 0) await store.hold(owner, held);
  return (await send(store, owner, api)) ?? page.evidence;
}

// Where reading the whole log did not help, the server's fingerprint then: it is not read again,
// page after page, until that changes.
const inVain = new Map<string, string>();

/** Bring the store in step for whoever is signed in now (`owner`, null signed out), given the
 * server's fingerprint, null when it is not known. True when the two are seen to hold the same. */
export async function reconcile(
  store: Store,
  owner: string | null,
  server: string | null,
  api: EvidenceApi,
): Promise<boolean> {
  const agree = await inStep(store, owner, server, api);
  // Once they agree, the same fingerprint seen later is a server that went back.
  if (agree && owner !== null) inVain.delete(owner);
  return agree;
}

async function inStep(
  store: Store,
  owner: string | null,
  server: string | null,
  api: EvidenceApi,
): Promise<boolean> {
  if (owner === null) return false;
  const mine = await store.owned(owner);
  if (server === printOf(mine)) {
    if (mine.some((entry) => !entry.sent)) await store.markSent(mine.map((entry) => entry.id));
    return true;
  }
  try {
    const seen = await store.seen(owner);
    let there = await exchange(store, owner, seen, api);
    let here = await store.owned(owner);
    if (there === printOf(here)) return true;
    // An answer given meanwhile goes with the next send; it is no sign of a loss.
    if (here.some((entry) => !entry.sent) || inVain.get(owner) === there) return false;
    if (seen !== 0) {
      there = await exchange(store, owner, 0, api);
      here = await store.owned(owner);
      if (there === printOf(here)) return true;
    }
    inVain.set(owner, there);
  } catch {
    // Offline, or refused: the next time starts from what was reached.
  }
  return false;
}
