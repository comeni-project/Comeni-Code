import { describe, expect, it, test } from "vitest";
import type { ExamQuestion, StopOut, TopicPoolOut } from "../api/schema";
import { type Entry, type Event, entryOf } from "../learner/log";
import { lengths, picks, testable, topics } from "./assemble";

const stop = (id: string, exam = 6): StopOut => ({
  id,
  title: id,
  claim: "",
  level: "foundations",
  minutes: 1,
  region: { id: "r", name: "R" },
  needed_by: [],
  exam,
});
const stops = (count: number, exam = 6) =>
  Array.from({ length: count }, (_, at) => stop(`t${at}`, exam));
const pool = (node: string, size = 6): TopicPoolOut => ({
  node,
  questions: Array.from({ length: size }, (_, at) => ({ id: `${node}-q${at}` }) as ExamQuestion),
  level: "foundations",
  figures: [],
  images: [],
});
const at = (day: number) => new Date(Date.UTC(2026, 11, day));
const log = (...events: [string, Event, number][]): Entry[] =>
  events.map(([node, event, day], n) => entryOf(node, event, at(day), `id-${n}`));
const tested = (result: "solid" | "shaky" | "not-yet"): Event => ({ kind: "tested", result });

const perTopic = (all: { node: string }[]) => {
  const count = new Map<string, number>();
  for (const { node } of all) count.set(node, (count.get(node) ?? 0) + 1);
  return [...count.values()].sort();
};

it("testable: a topic with four exam questions or more", () => {
  expect(testable([stop("a", 3), stop("b", 4), stop("c", 0)]).map((s) => s.id)).toEqual(["b"]);
});

test.each<[number, number, number[]]>([
  [15, 6, [10, 20, 30]],
  [8, 6, [10, 20, 30]],
  [7, 6, [10, 20]],
  [5, 4, [10, 20]],
  [3, 6, [10]],
  [2, 6, [8]],
  [1, 4, [4]],
  [0, 6, []],
])("%i topics of %i questions offer %j", (count, exam, offered) => {
  expect(lengths(stops(count, exam))).toEqual(offered);
});

describe("topics", () => {
  it("takes as many as get two questions each, and no more than there are", () => {
    expect(topics(stops(20), [], 10, "1")).toHaveLength(5);
    expect(topics(stops(20), [], 30, "1")).toHaveLength(15);
    expect(topics(stops(3), [], 10, "1")).toHaveLength(3);
  });

  it("puts shaky first, then never tested, then the longest ago", () => {
    const entries = log(
      ["t0", tested("solid"), 2],
      ["t1", tested("shaky"), 9],
      ["t2", tested("solid"), 1],
      ["t4", tested("shaky"), 3],
      ["t4", tested("solid"), 8], // steady since
    );
    expect(topics(stops(5), entries, 10, "1")).toEqual(["t1", "t3", "t2", "t0", "t4"]);
  });

  it("breaks ties by the seed, the same way each time", () => {
    const once = topics(stops(20), [], 10, "5");
    expect(topics(stops(20), [], 10, "5")).toEqual(once);
    expect(topics(stops(20), [], 10, "6")).not.toEqual(once);
  });
});

describe("picks", () => {
  const pools = (count: number, size = 6) => stops(count).map((s) => pool(s.id, size));

  test.each<[number, number, number[]]>([
    [5, 10, [2, 2, 2, 2, 2]],
    [3, 10, [3, 3, 4]],
    [2, 8, [4, 4]],
    [15, 30, Array(15).fill(2)],
  ])("%i topics over %i questions get %j", (count, length, share) => {
    const made = picks(pools(count), [], length, "1");
    expect(made).toHaveLength(length);
    expect(perTopic(made)).toEqual(share);
    expect(new Set(made.map((pick) => pick.check)).size).toBe(length);
  });

  it("never asks about a topic twice in a row when it can be avoided", () => {
    for (let seed = 0; seed < 60; seed += 1) {
      for (const [count, length] of [
        [5, 10],
        [3, 10],
        [2, 8],
        [8, 30],
      ] as const) {
        const made = picks(pools(count), [], length, String(seed));
        expect(made.every((pick, n) => n === 0 || pick.node !== made[n - 1]?.node)).toBe(true);
      }
    }
    expect(picks(pools(1), [], 4, "1")).toHaveLength(4);
  });

  it("asks what the learner has answered least", () => {
    const answered = (check: string): Event => ({ kind: "answer", check, right: true, hints: 0 });
    const entries = log(
      ["t0", answered("t0-q0"), 1],
      ["t0", answered("t0-q1"), 1],
      ["t0", { kind: "unsure", check: "t0-q2" }, 1],
      ["t0", answered("t0-q3"), 1],
    );
    const made = picks(pools(5), entries, 10, "1").filter((pick) => pick.node === "t0");
    expect(made.map((pick) => pick.check).sort()).toEqual(["t0-q4", "t0-q5"]);
  });

  it("makes up what a shorter pool leaves, from the others", () => {
    const made = picks([pool("a", 2), pool("b"), pool("c")], [], 10, "1");
    expect(perTopic(made)).toEqual([2, 4, 4]);
  });
});
