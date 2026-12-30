import { describe, expect, it } from "vitest";
import { fingerprint } from "./fingerprint";
import { type Entry, entryOf } from "./log";
import { memoryStore, type Store, type Stored } from "./store";
import { type EvidenceApi, flush, reconcile } from "./sync";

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
function server(held: Entry[] = []) {
  let next = 0;
  let log = new Map<number, Entry>();
  const keep = (e: Entry) => {
    if (![...log.values()].some((x) => x.id === e.id)) log.set(++next, e);
  };
  for (const e of held) keep(e);
  const batches: Entry[][] = [];
  const fetches: number[] = [];
  const evidence = () => fingerprint(ids([...log.values()]));
  const api: EvidenceApi & { failing: boolean; lost: boolean } = {
    failing: false,
    lost: false, // the next send is stored, but its answer never arrives
    async send(_account: string, entries: Entry[]) {
      if (api.failing) throw new Error("offline");
      batches.push([...entries]);
      for (const e of entries) keep(e);
      if (api.lost) {
        api.lost = false;
        throw new Error("timed out");
      }
      return { evidence: evidence() };
    },
    async fetch(_account: string, after: number) {
      if (api.failing) throw new Error("offline");
      fetches.push(after);
      const newer = [...log].filter(([seq]) => seq > after);
      const page = newer.slice(0, 2); // pages of 2, so paging shows
      return {
        entries: page.map(([, e]) => e),
        seen: page.at(-1)?.[0] ?? after,
        more: newer.length > 2,
        evidence: evidence(),
      };
    },
  };
  return {
    api,
    batches,
    fetches,
    evidence,
    holds: () => ids([...log.values()]),
    /** Restore an older copy: only these are left, numbered as they were or afresh. */
    restore(kept: Entry[], fresh = false) {
      const left = [...log].filter(([, e]) => kept.some((k) => k.id === e.id));
      log = new Map(fresh ? left.map(([, e], at) => [at + 1, e]) : left);
      next = Math.max(0, ...log.keys());
    },
  };
}

const sentOf = async (store: Store) =>
  ids((await store.owned("ada")).filter((entry) => entry.sent));

describe("reconcile", () => {
  it("asks nothing when both hold the same", async () => {
    const store = memoryStore();
    const held = [entry(), entry(), entry()];
    await store.add(held.map(as("ada")));
    const { api, batches, fetches, evidence } = server(held);
    expect(await reconcile(store, "ada", evidence(), api)).toBe(true);
    expect([batches, fetches]).toEqual([[], []]);
    expect(await sentOf(store)).toEqual(ids(held)); // the server was seen to hold them
  });

  it("leaves signed-out entries alone: only a sign-in adopts them", async () => {
    const store = memoryStore();
    await store.add([entry(), entry()].map(as(null)));
    const { api, holds, evidence } = server();
    expect(await reconcile(store, "ada", evidence(), api)).toBe(true);
    expect(holds()).toEqual([]);
    expect(await store.owned(null)).toHaveLength(2);
  });

  it("sends only unsent entries, oldest first, in batches of 100, as they were written", async () => {
    const store = memoryStore();
    const already = entry();
    await store.add([as("ada", true)(already)]);
    const fresh = Array.from({ length: 250 }, () => entry());
    await store.add([...fresh].reverse().map(as("ada")));
    const { api, batches, evidence } = server([already]);
    await reconcile(store, "ada", evidence(), api);
    expect(batches.map((b) => b.length)).toEqual([100, 100, 50]);
    expect(batches.flat()).toEqual(fresh); // no owner, no sent mark
  });

  it("fetches in pages what another device wrote, and only that", async () => {
    const store = memoryStore();
    const first = [entry(), entry(), entry()];
    const there = server(first);
    await reconcile(store, "ada", there.evidence(), there.api);
    const elsewhere = entry();
    await there.api.send("ada", [elsewhere]);
    there.fetches.length = 0;
    expect(await reconcile(store, "ada", there.evidence(), there.api)).toBe(true);
    expect(there.fetches).toEqual([3]);
    expect(ids(await store.owned("ada"))).toEqual(ids([...first, elsewhere]));
  });

  it("signed out, touches nothing", async () => {
    const store = memoryStore();
    await store.add([as("ada", true)(entry()), as("ada")(entry()), as(null)(entry())]);
    const { api, batches, fetches } = server();
    await reconcile(store, null, null, api);
    expect([batches, fetches]).toEqual([[], []]);
    expect(await store.owned("ada")).toHaveLength(2);
    expect(await store.owned(null)).toHaveLength(1);
  });

  it("keeps another account's entries hidden, and never sends them as someone else's", async () => {
    const store = memoryStore();
    const adas = [entry(), entry()];
    await store.add([as("ada")(adas[0] as Entry), as("ada", true)(adas[1] as Entry)]);
    const grace = server();
    await reconcile(store, "grace", grace.evidence(), grace.api);
    expect(grace.holds()).toEqual([]);
    expect(await store.owned("grace")).toEqual([]);
    expect(ids(await store.owned("ada"))).toEqual(ids(adas));
  });
});

describe("a server that was restored", () => {
  const five = () => [entry(), entry(), entry(), entry(), entry()];

  it.each([
    ["its newest", (all: Entry[]) => all.slice(0, 2), false],
    ["its newest, and numbers afresh", (all: Entry[]) => all.slice(0, 2), true],
    ["some in the middle", (all: Entry[]) => [all[0], all[4]] as Entry[], false],
    ["everything", () => [], false],
  ])("gets back what it lost: %s", async (_name, left, fresh) => {
    const store = memoryStore();
    const all = five();
    await store.add(all.map(as("ada")));
    const there = server();
    await reconcile(store, "ada", there.evidence(), there.api);
    await store.setSeen("ada", 5); // as after a fetch
    there.restore(left(all), fresh);
    there.batches.length = 0;
    expect(await reconcile(store, "ada", there.evidence(), there.api)).toBe(true);
    expect(there.holds()).toEqual(ids(all));
    // Only what it lost was sent.
    expect(there.batches.flat()).toHaveLength(5 - left(all).length);
    expect(await sentOf(store)).toEqual(ids(all));
  });

  it("and written to by another device since, ends with everything on both sides", async () => {
    const store = memoryStore();
    const all = five();
    await store.add(all.map(as("ada")));
    const there = server();
    await reconcile(store, "ada", there.evidence(), there.api);
    await store.setSeen("ada", 5);
    there.restore(all.slice(0, 1), true);
    const elsewhere = [entry(), entry(), entry()];
    await there.api.send("ada", elsewhere); // under numbers this browser has already seen
    expect(await reconcile(store, "ada", there.evidence(), there.api)).toBe(true);
    expect(there.holds()).toEqual(ids([...all, ...elsewhere]));
    expect(ids(await store.owned("ada"))).toEqual(there.holds());
  });

  it("two tabs mending at once lose nothing and double nothing", async () => {
    const store = memoryStore();
    const all = five();
    await store.add(all.map(as("ada")));
    const there = server();
    await reconcile(store, "ada", there.evidence(), there.api);
    there.restore([]);
    const now = there.evidence();
    await Promise.all([1, 2].map(() => reconcile(store, "ada", now, there.api)));
    expect(there.holds()).toEqual(ids(all));
    expect(ids(await store.owned("ada"))).toEqual(ids(all));
  });
});

describe("when the two cannot agree", () => {
  it("having agreed since, reads the whole log again for the same fingerprint", async () => {
    const store = memoryStore();
    const [mine, theirs, later] = [entry(), entry(), entry()];
    await store.add([as("ada", true)(mine)]);
    const there = server([theirs]);
    const deaf: EvidenceApi = { ...there.api, send: async () => ({ evidence: there.evidence() }) };
    expect(await reconcile(store, "ada", there.evidence(), deaf)).toBe(false); // in vain
    const then = there.evidence();
    await store.forget("ada");
    expect(await reconcile(store, "ada", then, there.api)).toBe(true); // agreed, at the same one
    await store.add([as("ada")(later)]);
    await reconcile(store, "ada", then, there.api);
    there.restore([theirs]);
    expect(there.evidence()).toBe(then);
    expect(await reconcile(store, "ada", then, there.api)).toBe(true);
    expect(there.holds()).toEqual(ids([theirs, later]));
  });

  it("a lost answer to a send doubles nothing, and the next time agrees", async () => {
    const store = memoryStore();
    await store.add([entry(), entry()].map(as("ada")));
    const { api, holds, evidence } = server();
    api.lost = true;
    expect(await reconcile(store, "ada", evidence(), api)).toBe(false);
    expect(await reconcile(store, "ada", evidence(), api)).toBe(true);
    expect(holds()).toHaveLength(2);
  });

  it("offline, changes nothing, and says they do not", async () => {
    const store = memoryStore();
    await store.add([as("ada")(entry()), as("ada", true)(entry())]);
    const before = await store.owned("ada");
    const { api, evidence } = server();
    api.failing = true;
    expect(await reconcile(store, "ada", evidence(), api)).toBe(false);
    expect(await store.owned("ada")).toEqual(before);
  });

  it("reads the whole log once, not at every page, until the server's changes", async () => {
    const store = memoryStore();
    await store.add([as("ada", true)(entry())]);
    const there = server([entry()]);
    const stubborn: EvidenceApi = {
      fetch: there.api.fetch,
      send: async () => ({ evidence: there.evidence() }), // says yes, keeps nothing
    };
    for (let page = 0; page < 3; page += 1) {
      expect(await reconcile(store, "ada", there.evidence(), stubborn)).toBe(false);
    }
    expect(there.fetches.filter((after) => after === 0)).toHaveLength(1); // the first, which was the whole
    await there.api.send("ada", [entry()]);
    await reconcile(store, "ada", there.evidence(), stubborn);
    expect(there.fetches.filter((after) => after === 0)).toHaveLength(2);
  });
});

describe("flush", () => {
  it("answers whether everything went up, and marks only what did", async () => {
    const store: Store = memoryStore();
    await store.add([as("ada")(entry())]);
    const { api } = server();
    api.failing = true;
    expect(await flush(store, "ada", api)).toBe(false);
    expect(await sentOf(store)).toEqual([]);
    api.failing = false;
    expect(await flush(store, "ada", api)).toBe(true);
    expect(await sentOf(store)).toHaveLength(1);
  });
});

describe("whose entries they are", () => {
  it("is said with every send and every fetch", async () => {
    const store = memoryStore();
    await store.add([as("ada")(entry())]);
    const { api, evidence } = server([entry(), entry()]);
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
    await reconcile(store, "ada", evidence(), naming);
    expect(said.length).toBeGreaterThan(1);
    expect(new Set(said)).toEqual(new Set(["ada"]));
  });
});
