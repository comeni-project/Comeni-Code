import { describe, expect, it } from "vitest";
import type { ExamQuestion } from "../api/schema";
import { type Event, entryOf } from "../learner/log";
import { grade, pick, testAsk } from "./grade";

const option = (text: string, right = false, misconception = "") => ({
  text,
  right,
  misconception,
  figure: null,
});
const asking = (answer: ExamQuestion["answer"]): ExamQuestion => ({
  id: "q",
  title: "",
  claim: "",
  stem: [{ kind: "text", markdown: "Which?\n" }],
  answer,
  level: "foundations",
  rationale: "",
});
const choice = asking({
  kind: "choice",
  options: [option("A share", true), option("A count", false, "Not a count"), option("A length")],
});

describe("grade", () => {
  it("reads a choice by its option's place, and names the misconception", () => {
    expect(grade(choice, 0)).toEqual({ right: true, misconception: null });
    expect(grade(choice, 1)).toEqual({ right: false, misconception: "Not a count" });
    expect(grade(choice, 2)).toEqual({ right: false, misconception: null });
  });

  it("tells two options with the same words apart by place", () => {
    const twice = asking({ kind: "choice", options: [option("Same"), option("Same", true)] });
    expect(grade(twice, 0).right).toBe(false);
    expect(grade(twice, 1).right).toBe(true);
  });

  it("takes a number within its tolerance", () => {
    const number = asking({ kind: "number", value: 0.25, tolerance: 0.001 });
    expect(grade(number, 0.2505).right).toBe(true);
    expect(grade(number, 0.26).right).toBe(false);
  });

  it("takes a sequence in an accepted form", () => {
    const sequence = asking({ kind: "sequence", value: "U", accept: ["uracil"] });
    expect(grade(sequence, "Uracil").right).toBe(true);
    expect(grade(sequence, "T").right).toBe(false);
  });

  it("wants an order wholly right", () => {
    const order = asking({ kind: "order", steps: ["a", "b", "c"] });
    expect(grade(order, ["a", "b", "c"]).right).toBe(true);
    expect(grade(order, ["b", "a", "c"]).right).toBe(false);
  });

  it("grades a figure question by the selections its figure computes", () => {
    const traced = asking({ kind: "figure", figure: "path", accept: [["AC", "CG"]] });
    expect(grade(traced, ["AC", "CG"]).right).toBe(true);
    expect(grade(traced, ["CG"]).right).toBe(false);
  });
});

describe("pick", () => {
  const pool = ["a", "b", "c"].map((id) => ({ ...choice, id }));
  const answered = (check: string): Event => ({ kind: "answer", check, right: true, hints: 0 });
  const log = (node: string, ...events: Event[]) => events.map((event) => entryOf(node, event));

  it("starts with the pool's first, then takes the one answered least", () => {
    expect(pick(pool, "tpm", [])?.id).toBe("a");
    expect(pick(pool, "tpm", log("tpm", answered("a")))?.id).toBe("b");
    expect(
      pick(pool, "tpm", log("tpm", answered("a"), answered("b"), answered("c"), answered("a")))?.id,
    ).toBe("b");
  });

  it("counts an unsure, and no other node's answers", () => {
    expect(pick(pool, "tpm", log("tpm", { kind: "unsure", check: "a" }))?.id).toBe("b");
    expect(pick(pool, "tpm", log("k-mers", answered("a")))?.id).toBe("a");
  });

  it("is null for an empty pool", () => {
    expect(pick([], "tpm", [])).toBeNull();
  });
});

it("testAsk asks the question's own stem and answer", () => {
  expect(testAsk(choice)).toEqual({ stem: choice.stem, answer: choice.answer });
});

it("testAsk refuses a question a kit has yet to draw: the server draws it first", () => {
  const varied = asking({ kind: "varied", kit: "kmer-count", params: {}, answers: "number" });
  expect(() => testAsk(varied)).toThrow("is asked once drawn");
});
