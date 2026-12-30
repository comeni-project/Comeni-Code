import "fake-indexeddb/auto";
import { afterEach, describe, expect, it, vi } from "vitest";
import { type Entry, entryOf } from "./log";
import { memoryStore, openStore, type Store, type Stored } from "./store";

let n = 0;
function stored(owner: string | null, sent = false, node = "tpm"): Stored {
  n += 1;
  const entry: Entry = entryOf(
    node,
    { kind: "forgotten" },
    new Date(Date.UTC(2026, 11, 15, 10, n)),
  );
  return { ...entry, owner, sent };
}
const ids = (entries: readonly Stored[]) => entries.map((entry) => entry.id).sort();

afterEach(async () => {
  // A fresh database for each IndexedDB test.
  await new Promise<void>((done) => {
    const gone = indexedDB.deleteDatabase("code-learner");
    gone.onsuccess = gone.onerror = gone.onblocked = () => done();
  });
  vi.restoreAllMocks();
});

describe.each([
  ["IndexedDB", openStore],
  ["memory", async () => memoryStore()],
])("the %s store", (_name, open: () => Promise<Store>) => {
  it("adds entries and reads them back by owner", async () => {
    const store = await open();
    const [mine, theirs, nobodys] = [stored("ada"), stored("grace"), stored(null)];
    await store.add([mine, theirs, nobodys]);
    expect(ids(await store.owned("ada"))).toEqual([mine.id]);
    expect(ids(await store.owned(null))).toEqual([nobodys.id]);
  });

  it("skips an id it already holds", async () => {
    const store = await open();
    const entry = stored("ada");
    await store.add([entry]);
    await store.add([{ ...entry, sent: true }]);
    expect(await store.owned("ada")).toEqual([entry]);
  });

  it("adopts the signed-out entries for an account", async () => {
    const store = await open();
    const [a, b] = [stored(null), stored("grace")];
    await store.add([a, b]);
    await store.adopt("ada");
    expect(ids(await store.owned("ada"))).toEqual([a.id]);
    expect(await store.owned(null)).toEqual([]);
    expect(ids(await store.owned("grace"))).toEqual([b.id]);
  });

  it("marks entries sent", async () => {
    const store = await open();
    const entry = stored("ada");
    await store.add([entry]);
    await store.markSent([entry.id]);
    expect((await store.owned("ada"))[0]?.sent).toBe(true);
  });

  it("marks each of an owner's entries by whether the server holds it", async () => {
    const store = await open();
    const [lost, kept, theirs] = [stored("ada", true), stored("ada"), stored("grace", true)];
    await store.add([lost, kept, theirs]);
    await store.hold("ada", new Set([kept.id]));
    const mine = await store.owned("ada");
    expect(mine.filter((e) => e.sent).map((e) => e.id)).toEqual([kept.id]);
    expect((await store.owned("grace"))[0]?.sent).toBe(true);
  });

  it("forgets only what was sent, when asked, and nobody else's", async () => {
    const store = await open();
    const [sent, unsent, theirs] = [stored("ada", true), stored("ada"), stored("grace", true)];
    await store.add([sent, unsent, theirs]);
    await store.setSeen("ada", 5);
    await store.forget("ada", "sent");
    expect(ids(await store.owned("ada"))).toEqual([unsent.id]);
    expect(await store.seen("ada")).toBe(0);
    expect(await store.owned("grace")).toHaveLength(1);
  });

  it("forgets every entry of an owner", async () => {
    const store = await open();
    await store.add([stored("ada"), stored("ada", true), stored("grace")]);
    await store.forget("ada");
    expect(await store.owned("ada")).toEqual([]);
    expect(await store.owned("grace")).toHaveLength(1);
  });

  it("keeps the last seq seen per owner, 0 at first", async () => {
    const store = await open();
    expect(await store.seen("ada")).toBe(0);
    await store.setSeen("ada", 42);
    expect(await store.seen("ada")).toBe(42);
    expect(await store.seen("grace")).toBe(0);
  });
});

it("keeps what it holds across opening again", async () => {
  const entry = stored("ada");
  await (await openStore()).add([entry]);
  expect(await (await openStore()).owned("ada")).toEqual([entry]);
});

it("falls back to memory when IndexedDB cannot be opened", async () => {
  vi.spyOn(indexedDB, "open").mockImplementation(() => {
    throw new DOMException("private window", "InvalidStateError");
  });
  const store = await openStore();
  const entry = stored("ada");
  await store.add([entry]);
  expect(await store.owned("ada")).toEqual([entry]);
});

it("keeps the database at version 1 (A6): an older tab or release must still open it", async () => {
  await openStore();
  const [held] = await indexedDB.databases();
  expect(held).toEqual({ name: "code-learner", version: 1 });
});
