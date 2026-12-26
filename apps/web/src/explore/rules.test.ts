import { describe, expect, it } from "vitest";
import shared from "../../../../tests/fixtures/needs-cases.json";
import type { ExploreTopicOut } from "../api/schema";
import { Catalogue, columns, levelCounts, narrowTopics, narrowTracks, standing } from "./rules";
import { TOPICS, track } from "./topics.fixture";

const NONE = new Set<string>();
const CATALOGUE = new Catalogue(TOPICS);
const ids = (topics: { id: string }[]) => topics.map((topic) => topic.id);

describe("standing: a track to one learner", () => {
  const SALMON = track("Quantify", "salmon");

  it("is the whole walk back from its goals, with nothing known", () => {
    expect(standing(SALMON, CATALOGUE, NONE, NONE)).toMatchObject({
      total: 9,
      done: 0,
      minutes: 100,
      levels: ["first-steps", "intermediate"],
    });
  });

  it("leaves out what is known and what only that needed", () => {
    // Splicing goes with tpm; dna stays for k-mers.
    const one = standing(SALMON, CATALOGUE, new Set(["tpm"]), NONE);
    // Both are done with, as Home's tab counts them (#554).
    expect(one).toMatchObject({ total: 9, done: 2, minutes: 80 });
  });

  it("takes back a forgotten topic alone", () => {
    const known = new Set(["dna", "tpm", "em"]);
    const before = standing(SALMON, CATALOGUE, known, NONE).minutes;
    expect(standing(SALMON, CATALOGUE, known, new Set(["likelihood"])).minutes).toBe(
      before + 10 + 10,
    );
  });

  it("has nothing left when its goal is known and so is the rest", () => {
    const all = new Set(ids(TOPICS));
    expect(standing(SALMON, CATALOGUE, all, NONE)).toMatchObject({ done: 9, minutes: 0 });
  });

  it("keeps the way to a goal that is known", () => {
    expect(standing(track("T", "em"), CATALOGUE, new Set(["em"]), NONE)).toMatchObject({
      total: 3,
      done: 1,
      minutes: 20,
    });
  });
});

describe("narrowing", () => {
  const TRACKS = [track("Quantify", "salmon"), track("Read a table", "tpm")];

  it("finds a topic by its title or its claim, whatever the case", () => {
    expect(ids(narrowTopics(TOPICS, "K-MERS ", null))).toEqual(["kmers"]);
    expect(ids(narrowTopics(TOPICS, "what dna", null))).toEqual(["dna"]);
    expect(ids(narrowTopics(TOPICS, "", "introductory"))).toEqual(["alignment", "tpm"]);
    expect(narrowTopics(TOPICS, "dna", "advanced")).toEqual([]);
  });

  it("takes the words in any order, over title, claim and subject (review)", () => {
    expect(ids(narrowTopics(TOPICS, "algorithm em", null))).toEqual(["em"]);
    expect(ids(narrowTopics(TOPICS, "k mers", null))).toEqual(["kmers"]);
    expect(ids(narrowTopics(TOPICS, "statistics", null))).toEqual([
      "probability",
      "likelihood",
      "em",
    ]);
    expect(narrowTopics(TOPICS, "dna zebra", null)).toEqual([]);
  });

  it("finds a track by words of its name and its goals together", () => {
    const found = narrowTracks(TRACKS, CATALOGUE, "tpm table", null);
    expect(found.map((one) => one.name)).toEqual(["Read a table"]);
  });

  it("finds a track by its name, its goals, or a level it passes through", () => {
    const named = (words: string, level: string | null) =>
      narrowTracks(TRACKS, CATALOGUE, words, level).map((one) => one.name);
    expect(named("salmon", null)).toEqual(["Quantify"]);
    expect(named("table", null)).toEqual(["Read a table"]);
    expect(named("", "intermediate")).toEqual(["Quantify"]);
    expect(named("", "foundations")).toEqual(["Quantify", "Read a table"]);
    expect(named("", "advanced")).toEqual([]);
  });

  it("counts each level among what the words find", () => {
    expect(levelCounts(TOPICS, "")).toEqual([2, 3, 2, 2, 0]);
    expect(levelCounts(TOPICS, "dna")).toEqual([1, 0, 0, 0, 0]);
  });
});

describe("columns", () => {
  it("puts each subject in the shortest column, largest first, and loses none", () => {
    const laid = columns(TOPICS);
    expect(laid.map((column) => column.map((subject) => subject.name))).toEqual([
      ["Sequences"],
      ["Statistics"],
      ["Biology"],
    ]);
    expect(laid.flat().flatMap((subject) => subject.topics)).toHaveLength(9);
  });
});

describe("standing, on the cases the weaver runs (N5)", () => {
  interface Case {
    name: string;
    topics: { id: string; needs: { node: string }[] }[];
    goals: string[];
    known: string[];
    forgotten: string[];
    stops: string[];
  }
  for (const one of shared.cases as Case[]) {
    it(one.name, () => {
      const topics = one.topics.map(
        (t) =>
          ({
            id: t.id,
            needs: t.needs.map((n) => n.node),
            title: t.id,
            claim: "",
            minutes: 1,
            level: "introductory",
            region: { id: "core", name: "Core" },
          }) as ExploreTopicOut,
      );
      const at = standing(
        track("T", ...one.goals),
        new Catalogue(topics),
        new Set(one.known),
        new Set(one.forgotten),
      );
      const left = one.stops.filter((id) => !one.known.includes(id));
      expect(at.total - at.done).toBe(left.length);
      expect(at.minutes).toBe(left.length);
    });
  }
});
