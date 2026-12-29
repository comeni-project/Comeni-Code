import { describe, expect, it } from "vitest";
import { type AnswerOf, isRight, listed, readings, rightAnswer, score } from "./grading";

const sequence: AnswerOf<"sequence"> = {
  kind: "sequence",
  value: "ACGTTGA",
  accept: ["ACGTTGA*"],
  exact: false,
};
const order: AnswerOf<"order"> = { kind: "order", steps: ["A", "B", "C", "D"] };

describe("grading, the server's rule (M4Q.3)", () => {
  it("ignores case and spaces in a sequence, and takes an accepted form", () => {
    expect(isRight(sequence, "acg ttga")).toBe(true);
    expect(isRight(sequence, "acgttga*")).toBe(true);
    expect(isRight(sequence, "ACGTTG")).toBe(false);
    expect(isRight(sequence, "   ")).toBe(false);
  });

  it("trims only the ends of an exact sequence", () => {
    const exact = { ...sequence, value: "FASTQ", accept: [], exact: true };
    expect(isRight(exact, " FASTQ ")).toBe(true);
    expect(isRight(exact, "fastq")).toBe(false);
  });

  it("scores an order by the pairs in order", () => {
    expect(score(order, ["A", "B", "C", "D"])).toBe(1);
    expect(score(order, ["A", "B", "D", "C"])).toBeCloseTo(5 / 6);
    expect(score(order, ["B", "C", "D", "A"])).toBeCloseTo(3 / 6);
    expect(score(order, ["D", "C", "B", "A"])).toBe(0);
    expect(isRight(order, ["A", "B", "D", "C"])).toBe(false);
  });

  it("answers nothing for a question its kit has yet to draw", () => {
    expect(score({ kind: "varied", kit: "kmer-count", params: {}, answers: "number" }, "8")).toBe(
      0,
    );
  });

  it("says the right answer in words, one rule per kind", () => {
    expect(rightAnswer({ kind: "number", value: 5, unit: "TPM" })).toBe("5 TPM");
    expect(rightAnswer(order)).toBe("A → B → C → D");
  });
});

describe("a figure question (M6.6b spec, M6FA.3)", () => {
  const PATH = ["ACG", "CGT", "GTT", "TTA", "TAG"];
  const traced = (accept: string[][]): AnswerOf<"figure"> => ({
    kind: "figure",
    figure: "trace-path",
    accept,
  });

  it("is right when the k-mers picked, in order, are one of its figure's selections", () => {
    expect(isRight(traced([PATH]), PATH)).toBe(true);
    expect(isRight(traced([PATH]), ["ACG", "CGT", "GTC"])).toBe(false);
    expect(isRight(traced([["GTC"], ["TCA"], ["CAG"]]), ["TCA"])).toBe(true);
  });

  it("is wrong with no answer computed, or a string", () => {
    expect(isRight(traced([]), PATH)).toBe(false);
    expect(isRight(traced([PATH]), "ACG")).toBe(false);
  });

  it("grades a figure option by its stem", () => {
    const options: AnswerOf<"choice"> = {
      kind: "choice",
      options: [
        { text: "", right: true, figure: "plain-a" },
        { text: "", right: false, figure: "plain-b" },
      ],
    };
    expect(isRight(options, "plain-a")).toBe(true);
    expect(isRight(options, "plain-b")).toBe(false);
  });
});

describe("readings: what a typed number may mean", () => {
  it.each<[string, number[]]>([
    ["0.8", [0.8]],
    [" 12 ", [12]],
    ["-3", [-3]],
    ["1e6", [1000000]],
    ["0,8", [0.8]],
    ["1,000,000", [1000000]],
    ["1 000 000", [1000000]],
    ["1.000.000", [1000000]],
    ["1,234.5", [1234.5]],
    ["750,000", [750, 750000]], // a decimal comma, or thousands: either may be meant
    ["750.000", [750, 750000]],
    ["", []],
    ["lots", []],
    ["8/10", []],
    ["1,2,3", []],
  ])("%j", (typed, expected) => {
    expect(readings(typed)).toEqual(expected);
  });

  it("is right when either reading is", () => {
    const number: AnswerOf<"number"> = { kind: "number", value: 750000, tolerance: 1 };
    expect(isRight(number, "750,000")).toBe(true);
    expect(isRight({ ...number, value: 750 }, "750,000")).toBe(true);
    expect(isRight(number, "75,000")).toBe(false);
  });
});

describe("what a question lists of its answer (review's Changes)", () => {
  it("says a number's unit after what a varied question is drawn by", () => {
    expect(listed({ kind: "number", value: 3, unit: "TPM" })).toEqual({
      lines: [],
      after: ["in TPM"],
    });
    expect(listed({ kind: "order", steps: ["a", "b"] }).lines).toEqual(["· a", "· b"]);
  });
});
