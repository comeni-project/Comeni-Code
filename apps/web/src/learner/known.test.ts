import { describe, expect, it } from "vitest";
import { checksOf, forgotten, known, passed } from "./known";
import { type Entry, type Event, entryOf, problemCheck } from "./log";

// Entries a minute apart, in the order given, so `at` orders them as written.
function log(...events: [string, Event][]): Entry[] {
  return events.map(([node, event], at) =>
    entryOf(
      node,
      event,
      new Date(Date.UTC(2026, 11, 15, 10, at)),
      `id-${String(at).padStart(3, "0")}`,
    ),
  );
}
const right = (check: string, hints = 0): Event => ({ kind: "answer", check, right: true, hints });
const wrong = (check: string): Event => ({ kind: "answer", check, right: false, hints: 0 });

describe("entryOf", () => {
  it("fills the id, the version, the time and an answer's empty fields", () => {
    const entry = entryOf("tpm", right("q1", 2), new Date("2026-12-15T10:00:00Z"), "an-id");
    expect(entry).toEqual({
      id: "an-id",
      v: 1,
      at: "2026-12-15T10:00:00.000Z",
      node: "tpm",
      kind: "answer",
      check: "q1",
      right: true,
      hints: 2,
      misconception: null,
      stepBack: null,
    });
  });

  it("keeps the misconception a wrong answer matched", () => {
    const entry = entryOf("tpm", {
      kind: "answer",
      check: "q1",
      right: false,
      hints: 0,
      misconception: "TPM is not a count of reads",
    });
    expect(entry).toMatchObject({ v: 1, misconception: "TPM is not a count of reads" });
  });

  it("writes unsure, a kind added later, at version 2 (M8.3 P4)", () => {
    const entry = entryOf("tpm", { kind: "unsure", check: "q1" }, new Date(0), "an-id");
    expect(entry).toEqual({
      id: "an-id",
      v: 2,
      at: "1970-01-01T00:00:00.000Z",
      node: "tpm",
      kind: "unsure",
      check: "q1",
    });
  });

  it("makes a fresh id when none is given", () => {
    const [a, b] = [entryOf("tpm", { kind: "forgotten" }), entryOf("tpm", { kind: "forgotten" })];
    expect(a.id).not.toBe(b.id);
  });
});

describe("known", () => {
  it("is the latest known or forgotten per node", () => {
    const entries = log(
      ["tpm", { kind: "known", source: "own-word" }],
      ["k-mers", { kind: "known", source: "checks" }],
      ["tpm", { kind: "forgotten" }],
    );
    expect([...known(entries)]).toEqual(["k-mers"]);
  });

  it("never makes a node known from answers alone", () => {
    expect(known(log(["tpm", right("q1")]))).toEqual(new Set());
  });

  it("counts a node placement found known, and nothing from unsure", () => {
    const entries = log(
      ["tpm", { kind: "known", source: "placement" }],
      ["k-mers", { kind: "unsure", check: "q1" }],
    );
    expect([...known(entries)]).toEqual(["tpm"]);
  });

  it("takes a self-test's word only through known and forgotten (M8.7 S5)", () => {
    const tested: Event = { kind: "tested", result: "not-yet" };
    expect(entryOf("tpm", tested, new Date(0), "x")).toEqual({
      id: "x",
      v: 3,
      at: "1970-01-01T00:00:00.000Z",
      node: "tpm",
      kind: "tested",
      result: "not-yet",
    });
    const entries = log(
      ["tpm", { kind: "known", source: "self-test" }],
      ["tpm", tested],
      ["k-mers", { kind: "tested", result: "solid" }],
    );
    expect([...known(entries)]).toEqual(["tpm"]);
  });

  it("orders by time, then by id, not by place in the log", () => {
    const [first, second] = log(
      ["tpm", { kind: "known", source: "checks" }],
      ["tpm", { kind: "forgotten" }],
    );
    expect(known([second as Entry, first as Entry])).toEqual(new Set());
    const tie = { ...(first as Entry), at: (second as Entry).at };
    expect(known([second as Entry, tie])).toEqual(new Set()); // id-001 after id-000
  });

  it("ignores an entry of an unknown version or kind, never throws", () => {
    const strange = [
      { id: "a", v: 2, at: "2026-12-15T10:00:00Z", node: "tpm", kind: "known", source: "checks" },
      { id: "b", v: 1, at: "2026-12-15T10:01:00Z", node: "tpm", kind: "mastered" },
    ] as unknown as Entry[];
    expect(known(strange)).toEqual(new Set());
    expect(passed(["q1"], "tpm", strange)).toBe(false);
  });
});

describe("forgotten", () => {
  it("is the topics last forgotten, and none known since", () => {
    const entries = log(
      ["tpm", { kind: "known", source: "checks" }],
      ["k-mers", { kind: "forgotten" }],
      ["tpm", { kind: "forgotten" }],
      ["k-mers", { kind: "known", source: "placement" }],
    );
    expect([...forgotten(entries)]).toEqual(["tpm"]);
  });
});

describe("passed", () => {
  it("wants every check answered right at least once", () => {
    expect(passed(["q1", "q2"], "tpm", log(["tpm", right("q1")]))).toBe(false);
    expect(passed(["q1", "q2"], "tpm", log(["tpm", right("q1")], ["tpm", right("q2")]))).toBe(true);
  });

  it("counts a right answer that used hints", () => {
    expect(passed(["q1"], "tpm", log(["tpm", wrong("q1")], ["tpm", right("q1", 3)]))).toBe(true);
  });

  it("does not count a check whose answer was shown, until it is answered right after", () => {
    const shown: [string, Event] = ["tpm", { kind: "shown", check: "q1" }];
    expect(passed(["q1"], "tpm", log(shown))).toBe(false);
    expect(passed(["q1"], "tpm", log(shown, ["tpm", right("q1")]))).toBe(true);
  });

  it("counts only answers after the node's latest forgotten", () => {
    const entries = log(["tpm", right("q1")], ["tpm", { kind: "forgotten" }], ["tpm", wrong("q1")]);
    expect(passed(["q1"], "tpm", entries)).toBe(false);
  });

  it("reads only this node's answers", () => {
    expect(passed(["q1"], "tpm", log(["k-mers", right("q1")]))).toBe(false);
  });

  it("is false for a node with no checks", () => {
    expect(passed([], "tpm", [])).toBe(false);
  });

  it("leaves a known node known when checks are added later: known alone decides", () => {
    const entries = log(["tpm", right("q1")], ["tpm", { kind: "known", source: "checks" }]);
    expect(passed(["q1", "q2"], "tpm", entries)).toBe(false);
    expect(known(entries).has("tpm")).toBe(true);
  });
});

describe("a replaced problem (#621)", () => {
  it("does not take the old one's right answer", () => {
    const entries = log(["tpm", right(problemCheck("de-bruijn"))]);
    const checks = (kit: string) => checksOf({ questions: [], problem: { kit } });
    expect(passed(checks("de-bruijn"), "tpm", entries)).toBe(true);
    expect(passed(checks("overlap"), "tpm", entries)).toBe(false);
  });
});

describe("checksOf", () => {
  it("is the try ids, and problem when the node has one", () => {
    const questions = [{ id: "q1" }, { id: "q2" }];
    expect(checksOf({ questions, problem: null })).toEqual(["q1", "q2"]);
    expect(checksOf({ questions, problem: { kit: "de-bruijn" } })).toEqual([
      "q1",
      "q2",
      "problem:de-bruijn",
    ]);
    expect(checksOf({ questions: [] })).toEqual([]);
  });
});

describe("a log read once (the second audit: each hook sorted it again)", () => {
  it("answers the same set for the same log, and a new one once it changes", () => {
    // Timed a minute apart (`log`), so the forgetting comes after the knowing.
    const both = log(["tpm", { kind: "known", source: "checks" }], ["tpm", { kind: "forgotten" }]);
    const first = both.slice(0, 1);
    expect(known(first)).toBe(known(first));
    expect(forgotten(first)).toBe(forgotten(first));
    expect(known(both)).not.toBe(known(first));
    expect([...known(both)]).toEqual([]);
  });
});
