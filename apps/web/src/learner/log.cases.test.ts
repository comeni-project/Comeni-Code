// The evidence entry's shared cases (N5): the server hands each back as this writes it
// (apps/api/tests/test_shared_cases.py), and this reads what it wrote.
import { describe, expect, it } from "vitest";
import cases from "../../../../tests/fixtures/evidence-entries.json";
import { type Event, entryOf, readable } from "./log";

describe("entryOf, as an entry is kept", () => {
  for (const one of cases.cases) {
    it(one.name, () => {
      expect(entryOf(one.node, one.event as Event, new Date(cases.at), cases.id)).toEqual(
        one.entry,
      );
    });
  }
});

describe("readable (self-hosting part 2, A5)", () => {
  const [first] = cases.cases;
  const entry = { ...first?.entry } as Record<string, unknown>;

  it("reads every entry this app writes", () => {
    for (const one of cases.cases) expect(readable(one.entry), one.name).toBe(true);
  });

  it("reads one an older server rewrote, and one with a field added since", () => {
    expect(readable({ ...entry, at: "2026-12-15T10:00:00Z" })).toBe(true);
    expect(readable({ ...entry, mood: "calm" })).toBe(true);
  });

  it.each([
    ["a later kind", { v: 9, kind: "dreamt" }],
    ["a known kind at a later version", { v: 9 }],
    ["no time", { at: "yesterday" }],
    ["a time in no zone", { at: "2026-12-15T10:00:00" }],
    ["a time that is not ISO", { at: "1 Jan 2030 Z" }],
    ["a year alone", { at: "2026Z" }],
    ["a year past the calendar's", { at: "+275760-09-13T00:00:00.000Z" }],
    ["no node", { node: null }],
    ["an answer that is neither right nor wrong", { right: "yes" }],
  ])("leaves out %s", (_name, wrong) => {
    expect(readable({ ...entry, ...wrong })).toBe(false);
  });

  it("leaves out what is no entry", () => {
    for (const nothing of [null, 7, "x", []]) expect(readable(nothing)).toBe(false);
  });
});
