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

  it("drops other owners' sent entries and keeps their unsent ones and all of its own", async () => {
    const store = await open();
    const [sentTheirs, unsentTheirs, sentMine, unsentMine] = [
      stored("grace", true),
      stored("grace", false),
      stored("ada", true),
      stored("ada", false),
    ];
    await store.add([sentTheirs, unsentTheirs, sentMine, unsentMine]);
    await store.dropSent("ada");
    expect(ids(await store.owned("grace"))).toEqual([unsentTheirs.id]);
    expect(ids(await store.owned("ada"))).toEqual(ids([sentMine, unsentMine]));
  });

  it("forgets every entry of an owner", async () => {
    const store = await open();
    await store.add([stored("ada"), stored("ada", true), stored("grace")]);
    await store.forget("ada");
    expect(await store.owned("ada")).toEqual([]);
    expect(await store.owned("grace")).toHaveLength(1);
  });

  it("forgets how far other owners had fetched when their sent entries go", async () => {
    const store = await open();
    await store.setSeen("ada", 5);
    await store.setSeen("grace", 7);
    await store.dropSent("grace");
    expect(await store.seen("ada")).toBe(0);
    expect(await store.seen("grace")).toBe(7);
    await store.forget("grace");
    expect(await store.seen("grace")).toBe(0);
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
