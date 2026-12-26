import { describe, expect, it } from "vitest";
import shared from "../../../../tests/fixtures/needs-cases.json";
import type { ExploreTopicOut } from "../api/schema";
import { NeedsCycle, RouteGraph } from "./RouteGraph";

const topic = (id: string, needs: string[] = []) =>
  ({
    id,
    needs,
    title: id,
    claim: "",
    minutes: 1,
    level: "introductory",
    region: { id: "core", name: "Core" },
  }) as ExploreTopicOut;

interface Case {
  name: string;
  topics: { id: string; needs: { node: string }[] }[];
  goals: string[];
  known: string[];
  forgotten: string[];
  stops: string[];
  needed_by: Record<string, string[]>;
}
const cases = shared.cases as Case[];

describe("RouteGraph, on the cases the weaver runs (N5)", () => {
  for (const one of cases) {
    it(one.name, () => {
      const graph = RouteGraph.ofTopics(
        one.topics.map((t) =>
          topic(
            t.id,
            t.needs.map((n) => n.node),
          ),
        ),
      );
      const { stops } = graph.route(one.goals, new Set(one.known), new Set(one.forgotten));
      expect([...stops].sort()).toEqual([...one.stops].sort());
      for (const stop of stops) {
        const on = graph.neededBy(stop).filter((id) => stops.has(id));
        expect([...on].sort()).toEqual(
          [...((one.needed_by as Record<string, string[]>)[stop] ?? [])].sort(),
        );
      }
    });
  }
});

describe("RouteGraph, the web's own questions", () => {
  it("is built once for one answer, however many ask", () => {
    const topics = [topic("a"), topic("b", ["a"])];
    expect(RouteGraph.ofTopics(topics)).toBe(RouteGraph.ofTopics(topics));
    expect(RouteGraph.ofTopics([...topics])).not.toBe(RouteGraph.ofTopics(topics));
  });

  const diamond = RouteGraph.ofTopics([
    topic("a"),
    topic("b", ["a"]),
    topic("c", ["a"]),
    topic("d", ["b", "c"]),
  ]);

  it("says a node's depth, one past the deepest thing it needs", () => {
    expect(["a", "b", "c", "d"].map((id) => diamond.depth(id))).toEqual([0, 1, 1, 2]);
  });

  it("walks up to everything that needs a node", () => {
    expect([...diamond.above(["b"])].sort()).toEqual(["b", "d"]);
  });

  it("refuses a cycle", () => {
    const round = RouteGraph.ofTopics([topic("a", ["b"]), topic("b", ["a"])]);
    expect(() => round.depth("a")).toThrow(NeedsCycle);
  });
});
