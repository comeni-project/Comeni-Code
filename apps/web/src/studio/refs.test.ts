// The refs and keys Python reads, read here by the same cases (part 7 spec, E2):
// tests/fixtures/item-refs.json and targets.json, which pytest runs too.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import {
  type ItemRef,
  mergeText,
  readItemRef,
  readMergeTarget,
  readScoreKey,
  refText,
  type ScoreKey,
  scoreText,
} from "./refs";

const fixture = (name: string) =>
  JSON.parse(readFileSync(resolve(process.cwd(), `../../tests/fixtures/${name}`), "utf8"));
const ITEMS: { read: { text: string; ref: ItemRef }[]; refused: string[] } =
  fixture("item-refs.json");
const TARGETS: {
  scores: { read: { text: string; key: ScoreKey }[]; refused: string[] };
} = fixture("targets.json");

describe("an item's ref", () => {
  it.each(ITEMS.read)("reads $text, and writes it back", ({ text, ref }) => {
    expect(readItemRef(text)).toEqual(ref);
    expect(refText(ref)).toBe(text);
  });

  it.each(ITEMS.refused)("refuses %j", (text) => {
    expect(readItemRef(text)).toBeNull();
  });
});

describe("a skeleton's score key", () => {
  it.each(TARGETS.scores.read)("reads $text, and writes it back", ({ text, key }) => {
    const read = readScoreKey(text);
    expect(read).toEqual(key);
    expect(read && scoreText(read)).toBe(text);
  });

  it.each(TARGETS.scores.refused)("refuses %j", (text) => {
    expect(readScoreKey(text)).toBeNull();
  });
});

describe("a merge target", () => {
  it("reads what it writes, for a node and a request", () => {
    for (const target of [
      { kind: "node", id: "tpm" },
      { kind: "request", id: "4f0c" },
    ] as const) {
      expect(readMergeTarget(mergeText(target))).toEqual(target);
    }
    expect(readMergeTarget("")).toBeNull();
    expect(readMergeTarget("stub/s1")).toBeNull();
  });
});
