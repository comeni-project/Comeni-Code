// The cases code-schema's grading runs too (one-representation spec, N5; #563).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import type { AnswerKind } from "../api/schema";
import { type Answer, type Given, score } from "./grading";

interface Case {
  name: string;
  kind: AnswerKind;
  answer?: number | string;
  tolerance?: number;
  accept?: string[];
  exact?: boolean;
  options?: string[];
  right?: number;
  steps?: string[];
  selections?: string[][];
  given: number | string | string[];
  score: number;
}

const { cases } = JSON.parse(
  readFileSync(resolve(process.cwd(), "../../tests/fixtures/grading-cases.json"), "utf8"),
) as { cases: Case[] };

const answerOf = (one: Case): Answer => {
  switch (one.kind) {
    case "choice":
      return {
        kind: "choice",
        options: (one.options ?? []).map((text, at) => ({ text, right: at === one.right })),
      };
    case "number":
      return { kind: "number", value: Number(one.answer), tolerance: one.tolerance ?? null };
    case "sequence":
      return {
        kind: "sequence",
        value: String(one.answer),
        accept: one.accept ?? [],
        exact: one.exact ?? false,
      };
    case "order":
      return { kind: "order", steps: one.steps ?? [] };
    case "figure":
      return { kind: "figure", figure: "f", accept: one.selections ?? [] };
  }
};

/** A learner types a number, and picks an option by its words. */
const givenOf = (one: Case): Given =>
  one.kind === "choice"
    ? (one.options?.[one.given as number] ?? "")
    : Array.isArray(one.given)
      ? one.given
      : String(one.given);

describe("grading, as the server grades", () => {
  it.each(cases)("$name", (one) => {
    expect(score(answerOf(one), givenOf(one))).toBeCloseTo(one.score);
  });
});
