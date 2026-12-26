import { describe, expect, it, test, vi } from "vitest";
import type { RouteOut } from "../api/schema";
import { LEVELS } from "../api/vocabulary";
import { rankOf } from "../common/levels";
import type { Answer } from "../exam/grade";
import { RouteGraph } from "../graph/RouteGraph";
import { SALMON as WOVEN } from "../route/salmon.fixture";
import { askable, choices, next, settled } from "./next";

const SALMON: RouteOut = { ...WOVEN, stops: WOVEN.stops.map((stop) => ({ ...stop, exam: 4 })) };
const only = (route: RouteOut, sizes: Record<string, number>): RouteOut => ({
  ...route,
  stops: route.stops.map((stop) => ({ ...stop, exam: sizes[stop.id] ?? 0 })),
});
const said = (answers: Record<string, Answer[]> = {}) => new Map(Object.entries(answers));
const ids = (stops: { id: string }[]) => stops.map((stop) => stop.id);

describe("settled", () => {
  test.each<[Answer[], ReturnType<typeof settled>]>([
    [[], null],
    [["right"], null],
    [["wrong"], null],
    [["right", "wrong"], null],
    [["right", "right"], "known"],
    [["right", "wrong", "right"], "known"],
    [["wrong", "right", "wrong"], "kept"],
    [["unsure"], "kept"],
    [["right", "unsure"], "kept"],
  ])("%j is %s", (answers, expected) => {
    expect(settled(answers)).toBe(expected);
  });
});

describe("askable", () => {
  it("leaves out the goal, and a stop with too few questions to settle", () => {
    const route = only(SALMON, { "k-mers": 3, tpm: 2, salmon: 6 });
    expect(ids(askable(route, said()))).toEqual(["k-mers"]);
  });

  it("leaves out a kept stop and every stop that needs it, however far", () => {
    const left = ids(askable(SALMON, said({ "k-mers": ["unsure"] })));
    expect(left).not.toContain("k-mers");
    expect(left).not.toContain("read-mapping"); // needs k-mers
    expect(left).not.toContain("multi-mapping-reads"); // needs read-mapping
    expect(left).toContain("sequence-alignment");
  });
});

describe("next", () => {
  it("builds the route's graph once per question", () => {
    const built = vi.spyOn(RouteGraph, "ofRoute");
    next(SALMON, said(), "foundations");
    expect(built).toHaveBeenCalledTimes(1);
    built.mockRestore();
  });

  it("finishes a topic it has begun before any other", () => {
    expect(next(SALMON, said({ probability: ["wrong"] }), "foundations")?.id).toBe("probability");
  });

  it("is null when nothing is left to ask", () => {
    expect(next(only(SALMON, {}), said(), "foundations")).toBeNull();
    expect(next(only(SALMON, { tpm: 4 }), said({ tpm: ["unsure"] }), "foundations")).toBeNull();
  });

  it("starts above the level chosen when the route has nothing at or below it", () => {
    expect(next(only(SALMON, { "em-algorithm": 4 }), said(), "first-steps")?.id).toBe(
      "em-algorithm",
    );
  });
});

describe("choices", () => {
  it("names each level there is to ask about by up to three of its topics, in route order", () => {
    const offered = choices(SALMON);
    expect(offered.map((choice) => choice.level)).toEqual(LEVELS.slice(0, 4));
    expect(offered[0]?.titles).toEqual([
      "DNA and genes",
      "Gene expression",
      "Short-read sequencing",
    ]);
  });

  it("leaves out a level with nothing to ask", () => {
    const offered = choices(only(SALMON, { "k-mers": 4 }));
    expect(offered).toEqual([{ level: "foundations", titles: ["k-mers"] }]);
  });
});

/** The weaver's walk, for the stand-in learner below: back from the goal, ending at a known stop. */
function without(route: RouteOut, known: ReadonlySet<string>): RouteOut {
  const on = new Set<string>(route.goals);
  for (let grew = true; grew; ) {
    grew = false;
    for (const stop of route.stops) {
      if (on.has(stop.id) || known.has(stop.id)) continue;
      if (stop.needed_by.some((by) => on.has(by.id))) {
        on.add(stop.id);
        grew = true;
      }
    }
  }
  const stops = route.stops
    .filter((stop) => on.has(stop.id))
    .map((stop) => ({ ...stop, needed_by: stop.needed_by.filter((by) => on.has(by.id)) }));
  return { ...route, stops };
}

/** A learner who knows every stop up to `knows`, and says "I don't know" to the rest. */
function play(knows: string, says: string) {
  const answers = new Map<string, Answer[]>();
  const known = new Set<string>();
  let route = SALMON;
  let questions = 0;
  for (let stop = next(route, answers, says); stop; stop = next(route, answers, says)) {
    const right = rankOf(stop.level) <= rankOf(knows);
    const so = [...(answers.get(stop.id) ?? []), right ? "right" : "unsure"] as Answer[];
    answers.set(stop.id, so);
    questions += 1;
    if (settled(so) === "known") {
      known.add(stop.id);
      route = without(SALMON, known);
    }
  }
  return { topics: answers.size, questions, stops: route.stops.length };
}

// The spec's table (P2).
test.each([
  ["first-steps", "first-steps", 11, 16, 12],
  ["foundations", "foundations", 10, 17, 6],
  ["introductory", "introductory", 7, 13, 2],
  ["intermediate", "intermediate", 6, 12, 1],
  ["foundations", "first-steps", 13, 23, 6],
  ["introductory", "first-steps", 15, 29, 2],
  ["intermediate", "first-steps", 15, 30, 1],
])("knows up to %s, says %s", (knows, says, topics, questions, stops) => {
  expect(play(knows, says)).toEqual({ topics, questions, stops });
});
