// Where the browser keeps the evidence log (M8.2 D3): IndexedDB, or memory for the tab when
// IndexedDB cannot be opened (a private window, a blocked upgrade), silently.
//
// Each entry carries the account that owns it (null: answered signed out) and whether the server
// has acknowledged it. Both belong to the store; neither is sent or exported.
import type { Entry } from "./log";

export type Stored = Entry & { owner: string | null; sent: boolean };

export interface Store {
  /** Keep these entries; an id already held is skipped. */
  add(entries: readonly Stored[]): Promise<void>;
  /** Every entry `owner` holds; null is the signed-out log. */
  owned(owner: string | null): Promise<Stored[]>;
  markSent(ids: readonly string[]): Promise<void>;
  /** The signed-out entries become `owner`'s. */
  adopt(owner: string): Promise<void>;
  /** Delete every sent entry not owned by `except`: the server holds them. Each other owner's
   * seen goes back to 0, so its next sign-in fetches its log again. */
  dropSent(except: string | null): Promise<void>;
  /** Delete every entry of `owner`, and how far it had fetched. */
  forget(owner: string): Promise<void>;
  /** The last seq fetched for `owner`; 0 before any. */
  seen(owner: string): Promise<number>;
  setSeen(owner: string, seq: number): Promise<void>;
}

const NAME = "code-learner";
const ENTRIES = "entries";
const META = "meta";
// IndexedDB cannot index null, so the signed-out owner is kept as "".
const NOBODY = "";

type Row = Stored & { owner: string };
const toRow = (entry: Stored): Row => ({ ...entry, owner: entry.owner ?? NOBODY });
const fromRow = (row: Row): Stored => ({ ...row, owner: row.owner === NOBODY ? null : row.owner });

/** The memory store: what `openStore` falls back to, and a store for tests. */
export function memoryStore(): Store {
  const rows = new Map<string, Stored>();
  const seen = new Map<string, number>();
  const where = (keep: (entry: Stored) => boolean) => {
    for (const [id, entry] of rows) if (!keep(entry)) rows.delete(id);
  };
  return {
    async add(entries) {
      for (const entry of entries) if (!rows.has(entry.id)) rows.set(entry.id, { ...entry });
    },
    async owned(owner) {
      return [...rows.values()].filter((entry) => entry.owner === owner).map((e) => ({ ...e }));
    },
    async markSent(ids) {
      for (const id of ids) {
        const entry = rows.get(id);
        if (entry) entry.sent = true;
      }
    },
    async adopt(owner) {
      for (const entry of rows.values()) if (entry.owner === null) entry.owner = owner;
    },
    async dropSent(except) {
      where((entry) => !entry.sent || entry.owner === except);
      for (const owner of [...seen.keys()]) if (owner !== except) seen.delete(owner);
    },
    async forget(owner) {
      where((entry) => entry.owner !== owner);
      seen.delete(owner);
    },
    async seen(owner) {
      return seen.get(owner) ?? 0;
    },
    async setSeen(owner, seq) {
      seen.set(owner, seq);
    },
  };
}

function done<T>(request: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

function finished(transaction: IDBTransaction): Promise<void> {
  return new Promise((resolve, reject) => {
    transaction.oncomplete = () => resolve();
    transaction.onerror = transaction.onabort = () => reject(transaction.error);
  });
}

function opened(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(NAME, 1);
    request.onupgradeneeded = () => {
      const entries = request.result.createObjectStore(ENTRIES, { keyPath: "id" });
      entries.createIndex("node", "node");
      entries.createIndex("owner", "owner");
      request.result.createObjectStore(META);
    };
    request.onsuccess = () => {
      // Another tab upgrading or deleting the database: let it, and this tab's next open finds it.
      request.result.onversionchange = () => request.result.close();
      resolve(request.result);
    };
    request.onerror = () => reject(request.error);
    request.onblocked = () => reject(new Error("the evidence store is blocked"));
  });
}

function indexedStore(db: IDBDatabase): Store {
  // Change every entry the test picks, in one transaction.
  async function each(pick: (row: Row) => "keep" | "delete" | Row, owner?: string) {
    const transaction = db.transaction(ENTRIES, "readwrite");
    const entries = transaction.objectStore(ENTRIES);
    const rows = await done<Row[]>(
      owner === undefined ? entries.getAll() : entries.index("owner").getAll(owner),
    );
    for (const row of rows) {
      const next = pick(row);
      if (next === "delete") entries.delete(row.id);
      else if (next !== "keep") entries.put(next);
    }
    await finished(transaction);
  }
  // Delete the seen marks the test picks.
  async function forgetSeen(pick: (key: string) => boolean) {
    const transaction = db.transaction(META, "readwrite");
    const meta = transaction.objectStore(META);
    for (const key of await done(meta.getAllKeys())) {
      if (typeof key === "string" && key.startsWith("seen:") && pick(key)) meta.delete(key);
    }
    await finished(transaction);
  }
  return {
    async add(list) {
      const transaction = db.transaction(ENTRIES, "readwrite");
      const entries = transaction.objectStore(ENTRIES);
      for (const entry of list) {
        // add, not put: an id already held is skipped, and its error is not the transaction's.
        const request = entries.add(toRow(entry));
        request.onerror = (event) => {
          event.preventDefault();
          event.stopPropagation();
        };
      }
      await finished(transaction);
    },
    async owned(owner) {
      const store = db.transaction(ENTRIES).objectStore(ENTRIES);
      const rows = await done<Row[]>(store.index("owner").getAll(owner ?? NOBODY));
      return rows.map(fromRow);
    },
    async markSent(ids) {
      const wanted = new Set(ids);
      await each((row) => (wanted.has(row.id) ? { ...row, sent: true } : "keep"));
    },
    async adopt(owner) {
      await each((row) => ({ ...row, owner }), NOBODY);
    },
    async dropSent(except) {
      const kept = except ?? NOBODY;
      await each((row) => (row.sent && row.owner !== kept ? "delete" : "keep"));
      await forgetSeen((key) => key !== `seen:${except}`);
    },
    async forget(owner) {
      await each(() => "delete", owner);
      await forgetSeen((key) => key === `seen:${owner}`);
    },
    async seen(owner) {
      const store = db.transaction(META).objectStore(META);
      return ((await done(store.get(`seen:${owner}`))) as number | undefined) ?? 0;
    },
    async setSeen(owner, seq) {
      const transaction = db.transaction(META, "readwrite");
      transaction.objectStore(META).put(seq, `seen:${owner}`);
      await finished(transaction);
    },
  };
}

/** The browser's store: IndexedDB when it opens, else memory for this tab. */
export async function openStore(): Promise<Store> {
  try {
    return indexedStore(await opened());
  } catch {
    return memoryStore();
  }
}
