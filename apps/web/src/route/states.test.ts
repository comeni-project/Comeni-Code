import { describe, expect, it } from "vitest";
import type { RouteOut } from "../api/schema";
import { type Entry, type Event, entryOf } from "../learner/log";
import { SALMON } from "./salmon.fixture";
import { statesOf, upNext } from "./states";

/** The route left when these are off it. */
const without = (...gone: string[]): RouteOut => {
  const stops = SALMON.stops
    .filter((stop) => !gone.includes(stop.id))
    .map((stop) => ({ ...stop, needed_by: stop.needed_by.filter((by) => !gone.includes(by.id)) }));
  return { ...SALMON, stops };
};
const answered = (...nodes: string[]): Entry[] =>
  nodes.map((node, n) => {
    const event: Event = { kind: "answer", check: "q", right: false, hints: 0 };
    return entryOf(node, event, new Date(n * 1000), `id-${n}`);
  });
const all = SALMON.stops.map((stop) => stop.id);

describe("upNext", () => {
  it("is the route's first stop", () => {
    expect(upNext(SALMON, new Set(), [])?.id).toBe("dna-and-genes");
  });

  it("is the topic last answered on, when it can start", () => {
    expect(upNext(SALMON, new Set(), answered("dna-and-genes", "probability"))?.id).toBe(
      "probability",
    );
  });

  it("passes over one since known, and one that cannot start yet", () => {
    const left = without("probability");
    expect(upNext(left, new Set(), answered("dna-and-genes", "probability"))?.id).toBe(
      "dna-and-genes",
    );
    expect(upNext(SALMON, new Set(), answered("salmon"))?.id).toBe("dna-and-genes");
  });

  it("is the goal when nothing else is left, and nothing when that is known", () => {
    const goal = without(...all.filter((id) => id !== "salmon"));
    expect(upNext(goal, new Set(), [])?.id).toBe("salmon");
    expect(upNext(goal, new Set(["salmon"]), [])).toBeNull();
  });
});

describe("statesOf", () => {
  it("says what each stop of the whole route is", () => {
    // gene-expression went only because what needed it did: it was never shown known.
    const gone = ["gene-expression", "splicing", "transcripts-and-isoforms"];
    const states = statesOf(
      SALMON,
      without(...gone),
      new Set(["splicing", "transcripts-and-isoforms"]),
      "dna-and-genes",
    );
    expect(states.get("splicing")).toBe("known");
    expect(states.get("gene-expression")).toBe("behind");
    expect(states.get("dna-and-genes")).toBe("next");
    expect(states.get("probability")).toBe("ready");
    expect(states.get("likelihood")).toBe("later");
    expect(states.get("salmon")).toBe("later");
    expect(states.size).toBe(SALMON.stops.length);
  });

  it("calls a goal known when it is, with nothing else left", () => {
    const goal = without(...all.filter((id) => id !== "salmon"));
    expect(statesOf(SALMON, goal, new Set(all), null).get("salmon")).toBe("known");
  });
});
