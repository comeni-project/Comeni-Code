import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { adoptSittings, dropSittings, keepSitting, readSitting, type Sitting } from "./sitting";

const sitting = (seed: string, more: Partial<Sitting> = {}): Sitting => ({
  v: 1,
  at: "2026-12-19T10:00:00.000Z",
  seed,
  length: 10,
  topics: ["a"],
  picks: [{ node: "a", check: "q" }],
  answers: [],
  done: false,
  ...more,
});

beforeEach(() => window.localStorage.clear());
afterEach(() => vi.restoreAllMocks());

describe("a test's place", () => {
  it("is kept per account and per goals, in whatever order the goals are", () => {
    keepSitting("u-1", ["salmon", "tpm"], sitting("1"));
    expect(readSitting("u-1", ["tpm", "salmon"])?.seed).toBe("1");
    expect(readSitting("u-1", ["salmon"])).toBeNull();
    expect(readSitting(null, ["salmon", "tpm"])).toBeNull();
  });

  it("goes with whoever signs in, and leaves with them", () => {
    keepSitting(null, ["salmon"], sitting("1"));
    adoptSittings("u-1");
    expect(readSitting(null, ["salmon"])).toBeNull();
    expect(readSitting("u-1", ["salmon"])?.seed).toBe("1");
    keepSitting("u-2", ["salmon"], sitting("2"));
    dropSittings("u-1");
    expect(readSitting("u-1", ["salmon"])).toBeNull();
    expect(readSitting("u-2", ["salmon"])?.seed).toBe("2");
  });

  it("reads nothing from what it did not write", () => {
    keepSitting(null, ["salmon"], sitting("1"));
    const key = window.localStorage.key(0) as string;
    for (const other of ["{", "null", '{"v":2}', '{"v":1,"seed":"1"}']) {
      window.localStorage.setItem(key, other);
      expect(readSitting(null, ["salmon"])).toBeNull();
    }
  });

  it("holds for the tab when storage is blocked", () => {
    for (const method of ["getItem", "setItem", "key"] as const)
      vi.spyOn(Storage.prototype, method).mockImplementation(() => {
        throw new Error("blocked");
      });
    keepSitting("u-9", ["salmon"], sitting("9"));
    expect(readSitting("u-9", ["salmon"])?.seed).toBe("9");
    dropSittings("u-9");
    expect(readSitting("u-9", ["salmon"])).toBeNull();
  });

  it("reads the newest when storage fills on the way", () => {
    keepSitting("u-1", ["salmon"], sitting("1"));
    const full = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new DOMException("full", "QuotaExceededError");
    });
    keepSitting("u-1", ["salmon"], sitting("1", { done: true }));
    expect(readSitting("u-1", ["salmon"])?.done).toBe(true);
    full.mockRestore();
    // Nor does a reload, which loses the tab's copy, find the older one.
    expect(window.localStorage).toHaveLength(0);
  });

  const early = { at: "2026-12-19T09:00:00.000Z" };
  it.each<[string, Partial<Sitting>, Partial<Sitting>, string]>([
    ["an unfinished one over a finished", early, { done: true }, "account"],
    ["an unfinished one over a finished, the other way", { done: true }, early, "signed out"],
    ["the later of two unfinished", early, {}, "signed out"],
    ["the later of two unfinished, the other way", {}, early, "account"],
  ])("at sign-in keeps %s", (_, account, signedOut, kept) => {
    keepSitting("u-1", ["salmon"], sitting("account", account));
    keepSitting(null, ["salmon"], sitting("signed out", signedOut));
    adoptSittings("u-1");
    expect(readSitting("u-1", ["salmon"])?.seed).toBe(kept);
    expect(readSitting(null, ["salmon"])).toBeNull();
  });
});
