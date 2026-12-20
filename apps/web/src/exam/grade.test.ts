import { describe, expect, it } from "vitest";
import type { ExamQuestionOut, FigureOut } from "../api/schema";
import { type Event, entryOf } from "../learner/log";
import { grade, pick, testAsk } from "./grade";

const base: ExamQuestionOut = {
  id: "q",
  kind: "choice",
  title: "",
  claim: "",
  stem: [{ kind: "text", markdown: "Which?\n" }],
  options: null,
  answer: null,
  unit: null,
  tolerance: null,
  accept: [],
  exact: false,
  steps: null,
  level: "foundations",
  rationale: "",
};
const option = (text: string, right = false, misconception: string | null = null) => ({
  text,
  right,
  misconception,
  figure: null,
});
const choice: ExamQuestionOut = {
  ...base,
  options: [option("A share", true), option("A count", false, "Not a count"), option("A length")],
};

describe("grade", () => {
  it("reads a choice by its option's place, and names the misconception", () => {
    expect(grade(choice, 0, [])).toEqual({ right: true, misconception: null });
    expect(grade(choice, 1, [])).toEqual({ right: false, misconception: "Not a count" });
    expect(grade(choice, 2, [])).toEqual({ right: false, misconception: null });
  });

  it("tells two options with the same words apart by place", () => {
    const twice = { ...choice, options: [option("Same"), option("Same", true)] };
    expect(grade(twice, 0, []).right).toBe(false);
    expect(grade(twice, 1, []).right).toBe(true);
  });

  it("takes a number within its tolerance", () => {
    const number = { ...base, kind: "number" as const, answer: 0.25, tolerance: 0.001 };
    expect(grade(number, 0.2505, []).right).toBe(true);
    expect(grade(number, 0.26, []).right).toBe(false);
  });

  it("takes a sequence in an accepted form", () => {
    const sequence = { ...base, kind: "sequence" as const, answer: "U", accept: ["uracil"] };
    expect(grade(sequence, "Uracil", []).right).toBe(true);
    expect(grade(sequence, "T", []).right).toBe(false);
  });

  it("wants an order wholly right", () => {
    const order = { ...base, kind: "order" as const, steps: ["a", "b", "c"] };
    expect(grade(order, ["a", "b", "c"], []).right).toBe(true);
    expect(grade(order, ["b", "a", "c"], []).right).toBe(false);
  });

  it("grades a figure question by the figure its stem places", () => {
    const traced = {
      ...base,
      kind: "figure" as const,
      stem: [...base.stem, { kind: "figure" as const, file: "path", caption: "" }],
    };
    const figure = {
      stem: "path",
      component: "kmer-graph",
      alt: "",
      data: {},
      derived: { answer: { accept: [["AC", "CG"]] } },
      source: null,
      interact: { task: "trace" },
    } as FigureOut;
    expect(grade(traced, ["AC", "CG"], [figure]).right).toBe(true);
    expect(grade(traced, ["CG"], [figure]).right).toBe(false);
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

it("testAsk gives a question as TestQuestion draws it", () => {
  expect(testAsk(choice)).toEqual({
    stem: choice.stem,
    kind: "choice" as const,
    options: ["A share", "A count", "A length"],
    optionFigures: [null, null, null],
    unit: "",
    steps: [],
    figure: null,
  });
});
