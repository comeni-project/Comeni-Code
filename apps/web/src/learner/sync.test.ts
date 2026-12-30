import { describe, expect, it } from "vitest";
import { type Entry, entryOf } from "./log";
import { memoryStore, type Store, type Stored } from "./store";
import { type EvidenceApi, flush, RefusedEntry, reconcile } from "./sync";

let n = 0;
function entry(node = "tpm"): Entry {
  n += 1;
  return entryOf(node, { kind: "forgotten" }, new Date(Date.UTC(2026, 11, 15, 10, 0, n)));
}
const as =
  (owner: string | null, sent = false) =>
  (e: Entry): Stored => ({ ...e, owner, sent });
const ids = (entries: readonly { id: string }[]) => entries.map((e) => e.id).sort();

/** The server as the browser sees it: one account's log, deduplicated by id, seq per entry. */
function server(held: Entry[] = [], { failing = false } = {}) {
  const log: Entry[] = [...held];
  const batches: Entry[][] = [];
  const api: EvidenceApi & { failing: boolean; lost: boolean } = {
    failing,
    lost: false, // the next send is stored, but its answer never arrives
    async send(_account, entries) {
      if (api.failing) throw new Error("offline");
      batches.push([...entries]);
      for (const e of entries) if (!log.some((x) => x.id === e.id)) log.push(e);
      if (api.lost) {
        api.lost = false;
        throw new Error("timed out");
      }
      return { seq: log.length };
    },
    async fetch(_account, after) {
      const page = log.slice(after, after + 2); // pages of 2, so paging shows
      const next = after + 2 < log.length ? after + 2 : null;
      return { entries: page, next };
    },
  };
  return { api, log, batches };
}

describe("reconcile", () => {
  it("adopts the signed-out entries at sign-in and sends them", async () => {
    const store = memoryStore();
    const answered = [entry(), entry()];
    await store.add(answered.map(as(null)));
    const { api, log } = server();
    await reconcile(store, "ada", null, api);
    expect(ids(log)).toEqual(ids(answered));
    expect((await store.owned("ada")).every((e) => e.sent)).toBe(true);
    expect(await store.owned(null)).toEqual([]);
  });

  it("sends only unsent entries, oldest first, in batches of 100", async () => {
    const store = memoryStore();
    const already = entry();
    await store.add([as("ada", true)(already)]);
    const fresh = Array.from({ length: 250 }, () => entry());
    await store.add([...fresh].reverse().map(as("ada")));
    const { api, batches } = server([already]);
    await reconcile(store, "ada", 1, api);
    expect(batches.map((b) => b.length)).toEqual([100, 100, 50]);
    expect(batches.flat().map((e) => e.id)).toEqual(fresh.map((e) => e.id));
  });

  it("sends entries without the store's owner and sent marks", async () => {
    const store = memoryStore();
    await store.add([as("ada")(entry())]);
    const { api, batches } = server();
    await reconcile(store, "ada", null, api);
    expect(Object.keys(batches[0]?.[0] ?? {})).not.toContain("owner");
    expect(Object.keys(batches[0]?.[0] ?? {})).not.toContain("sent");
  });

  it("duplicates nothing when a batch was stored but its answer was lost", async () => {
    const store = memoryStore();
    await store.add([entry(), entry()].map(as("ada")));
    const { api, log } = server();
    api.lost = true;
    await reconcile(store, "ada", null, api);
    expect((await store.owned("ada")).some((e) => e.sent)).toBe(false);
    await reconcile(store, "ada", null, api);
    expect(log).toHaveLength(2);
    expect((await store.owned("ada")).every((e) => e.sent)).toBe(true);
  });

  it("keeps a failed send's entries unsent, and the next reconcile sends them", async () => {
    const store = memoryStore();
    await store.add([as("ada")(entry())]);
    const { api, log } = server([], { failing: true });
    await reconcile(store, "ada", null, api);
    expect((await store.owned("ada"))[0]?.sent).toBe(false);
    api.failing = false;
    await reconcile(store, "ada", null, api);
    expect(log).toHaveLength(1);
  });

  it("fetches in pages when the server is ahead, from 0 in a new browser", async () => {
    const store = memoryStore();
    const elsewhere = [entry(), entry(), entry(), entry(), entry()];
    const { api } = server(elsewhere);
    await reconcile(store, "ada", 5, api);
    expect(ids(await store.owned("ada"))).toEqual(ids(elsewhere));
    expect((await store.owned("ada")).every((e) => e.sent)).toBe(true);
    expect(await store.seen("ada")).toBe(5);
  });

  it("fetches nothing when the server is level", async () => {
    const store = memoryStore();
    await store.setSeen("ada", 3);
    const { api } = server([entry(), entry(), entry()]);
    let asked = 0;
    const counting = {
      ...api,
      fetch: (account: string, after: number) => {
        asked += 1;
        return api.fetch(account, after);
      },
    };
    await reconcile(store, "ada", 3, counting);
    expect(asked).toBe(0);
  });

  it("keeps another account's unsent entries hidden, and sends them at its next sign-in", async () => {
    const store = memoryStore();
    const [unsentAda, sentAda] = [entry(), entry()];
    await store.add([as("ada")(unsentAda), as("ada", true)(sentAda)]);
    const grace = server();
    await reconcile(store, "grace", null, grace.api);
    expect(grace.log).toEqual([]); // never sent into another account
    expect(await store.owned("grace")).toEqual([]);
    expect(ids(await store.owned("ada"))).toEqual([unsentAda.id]); // sent ones dropped
    const ada = server();
    await reconcile(store, "ada", null, ada.api);
    expect(ids(ada.log)).toEqual([unsentAda.id]);
  });

  it("signed out: sends nothing and drops every account's sent entries", async () => {
    const store = memoryStore();
    await store.add([as("ada", true)(entry()), as("ada")(entry()), as(null)(entry())]);
    const { api, batches } = server();
    await reconcile(store, null, null, api);
    expect(batches).toEqual([]);
    expect(await store.owned("ada")).toHaveLength(1);
    expect(await store.owned(null)).toHaveLength(1);
  });
});

describe("signing out and back in (final review)", () => {
  it("brings the account's log back on the same browser", async () => {
    const store = memoryStore();
    const elsewhere = [entry(), entry(), entry()];
    const { api } = server(elsewhere);
    await reconcile(store, "ada", 3, api);
    await reconcile(store, null, null, api); // signed out: the sent entries go
    expect(await store.owned("ada")).toEqual([]);
    await reconcile(store, "ada", 3, api); // the server is no newer than before
    expect(ids(await store.owned("ada"))).toEqual(ids(elsewhere));
  });

  it("brings it back after another account signed in here", async () => {
    const store = memoryStore();
    const ada = server([entry(), entry()]);
    await reconcile(store, "ada", 2, ada.api);
    await reconcile(store, "grace", null, server().api);
    await reconcile(store, "ada", 2, ada.api);
    expect(await store.owned("ada")).toHaveLength(2);
  });
});

describe("an entry the server refuses (final review)", () => {
  it("is not resent, and never holds back the entries after it", async () => {
    const store = memoryStore();
    const [good, bad, later] = [entry(), entry(), entry()];
    await store.add([good, bad, later].map(as("ada")));
    const { api, log } = server();
    const refusing: EvidenceApi = {
      ...api,
      async send(_account, entries) {
        const at = entries.findIndex((e) => e.id === bad.id);
        if (at >= 0) throw new RefusedEntry(at);
        return api.send(_account, entries);
      },
    };
    expect(await flush(store, "ada", refusing)).toBe(true);
    expect(ids(log)).toEqual(ids([good, later]));
    // Still in this browser's log, never resent.
    expect(ids(await store.owned("ada"))).toEqual(ids([good, bad, later]));
    expect(await flush(store, "ada", refusing)).toBe(true);
    expect(log).toHaveLength(2);
  });
});

describe("flush", () => {
  it("answers whether everything went up", async () => {
    const store: Store = memoryStore();
    await store.add([as("ada")(entry())]);
    const { api } = server([], { failing: true });
    expect(await flush(store, "ada", api)).toBe(false);
    api.failing = false;
    expect(await flush(store, "ada", api)).toBe(true);
  });
});

describe("whose entries they are", () => {
  it("is said with every send and every fetch", async () => {
    const store = memoryStore();
    await store.add([as("ada")(entry())]);
    const { api } = server([entry(), entry()]);
    const said: string[] = [];
    const naming: EvidenceApi = {
      send: (account, entries) => {
        said.push(account);
        return api.send(account, entries);
      },
      fetch: (account, after) => {
        said.push(account);
        return api.fetch(account, after);
      },
    };
    await reconcile(store, "ada", 2, naming);
    expect(said.length).toBeGreaterThan(1);
    expect(new Set(said)).toEqual(new Set(["ada"]));
  });

  it("keeps them unsent when someone else is signed in by now", async () => {
    const store = memoryStore();
    await store.add([as("ada")(entry())]);
    const { api } = server([], { failing: true }); // CA0117 reads as any failed send
    expect(await flush(store, "ada", api)).toBe(false);
    expect((await store.owned("ada")).map((e) => e.sent)).toEqual([false]);
  });
});
