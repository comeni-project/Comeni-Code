// The cases code-schema's grading runs too (one-representation spec, N5; #563).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import type { AnswerKind, FigureOut } from "../api/schema";
import { type Given, type Gradable, score } from "./grading";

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

const questionOf = (one: Case): Gradable => ({
  kind: one.kind,
  answer: one.answer ?? null,
  tolerance: one.tolerance ?? null,
  accept: one.accept ?? [],
  exact: one.exact ?? false,
  steps: one.steps ?? null,
  options:
    one.options?.map((text, at) => ({ text, right: at === one.right, misconception: "" })) ?? null,
});

/** A learner types a number, and picks an option by its words. */
const givenOf = (one: Case): Given =>
  one.kind === "choice"
    ? (one.options?.[one.given as number] ?? "")
    : Array.isArray(one.given)
      ? one.given
      : String(one.given);

describe("grading, as the server grades", () => {
  it.each(cases)("$name", (one) => {
    const figure = {
      derived: { answer: { accept: one.selections ?? [] } },
    } as unknown as FigureOut;
    expect(score(questionOf(one), givenOf(one), figure)).toBeCloseTo(one.score);
  });
});
