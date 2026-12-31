// Where the browser keeps the evidence log (M8.2 D3): IndexedDB, or memory for the tab when
// IndexedDB cannot be opened (a private window, a blocked upgrade), silently.
//
// Each entry carries the account that owns it (null: answered signed out) and whether the server
// was last seen to hold it. Both belong to the store; neither is sent or exported. Nothing is
// deleted on the word of `sent`: a server may since have been restored (self-hosting part 2, A3).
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
  /** Mark each of `owner`'s entries by whether the server holds it. */
  hold(owner: string, held: ReadonlySet<string>): Promise<void>;
  /** Delete `owner`'s entries, or only the sent ones, and how far it had fetched. */
  forget(owner: string, only?: "sent"): Promise<void>;
  /** The last seq fetched for `owner`; 0 before any. */
  seen(owner: string): Promise<number>;
  setSeen(owner: string, seq: number): Promise<void>;
  /** Whether what was added outlives the page; answers once all of it is written. */
  lasting(): Promise<boolean>;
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
    async hold(owner, held) {
      for (const entry of rows.values()) if (entry.owner === owner) entry.sent = held.has(entry.id);
    },
    async forget(owner, only) {
      where((entry) => entry.owner !== owner || (only === "sent" && !entry.sent));
      seen.delete(owner);
    },
    async seen(owner) {
      return seen.get(owner) ?? 0;
    },
    async setSeen(owner, seq) {
      seen.set(owner, seq);
    },
    async lasting() {
      return false;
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
    // Always version 1 (self-hosting part 2, A6): another would shut out older tabs, and an older
    // release after a step back. An entry may gain fields; anything more is a second database.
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
    async hold(owner, held) {
      await each((row) => {
        const sent = held.has(row.id);
        return row.sent === sent ? "keep" : { ...row, sent };
      }, owner);
    },
    async forget(owner, only) {
      await each((row) => (only === "sent" && !row.sent ? "keep" : "delete"), owner);
      const transaction = db.transaction(META, "readwrite");
      transaction.objectStore(META).delete(`seen:${owner}`);
      await finished(transaction);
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
    async lasting() {
      // A transaction over both waits for every write asked for before it.
      await finished(db.transaction([ENTRIES, META], "readwrite"));
      return true;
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
