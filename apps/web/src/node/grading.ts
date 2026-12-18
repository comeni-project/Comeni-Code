// How right an answer is, by the rule code-schema's grading uses (M4.5 spec, M4.8c spec M4Q.3):
// a choice at its right option, a number within its tolerance, a sequence by its forms (case and
// spaces aside unless exact), an order by the share of step pairs in order. Only an order scores
// between 0 and 1. A figure question is right when the k-mers picked, in order, are one of the
// selections its figure computes (M6.6b spec, M6FA.3), so it is graded with its figure's record.
import type { FigureOut, QuestionOut } from "../api/schema";

export type Given = string | string[];

/** What grading reads of a question: a try question's fields and an exam question's alike. */
export type Gradable = Pick<
  QuestionOut,
  "kind" | "options" | "answer" | "tolerance" | "accept" | "exact" | "steps"
>;

/** Said when what is typed has no reading. */
export const NOT_A_NUMBER = "Enter a number, such as 0.8";

const DECIMAL = /^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i;

/** What a typed number may mean. A comma is a decimal point in some countries and parts thousands
 * in others, and a point the other way about, so `750,000` has two readings and either may be the
 * one meant; nothing when it is not a number. */
export function readings(typed: string): number[] {
  const text = typed.replace(/\s+/g, "");
  const found = new Set<number>();
  for (const [point, thousands] of [
    [".", ","],
    [",", "."],
  ] as const) {
    const [whole = "", ...rest] = text.split(point);
    if (rest.length > 1) continue;
    const groups = whole.split(thousands);
    const grouped =
      /^[+-]?\d{1,3}$/.test(groups[0] ?? "") && groups.slice(1).every((g) => /^\d{3}$/.test(g));
    if (groups.length > 1 && !grouped) continue;
    const plain = [groups.join(""), ...rest].join(".");
    if (DECIMAL.test(plain)) found.add(Number(plain));
  }
  return [...found].sort((a, b) => a - b);
}

const loose = (text: string) => text.replace(/\s+/g, "").toLowerCase();

/** The selections a figure's task makes right, from what its component computed. */
export function accepted(record: FigureOut | undefined): string[][] {
  const answer = record?.derived.answer as { accept?: string[][] } | undefined;
  return answer?.accept ?? [];
}

export function score(question: Gradable, given: Given, figure?: FigureOut): number {
  if (question.kind === "figure") {
    if (!Array.isArray(given)) return 0;
    const picked = given.join(" ");
    return accepted(figure).some((selection) => selection.join(" ") === picked) ? 1 : 0;
  }
  if (question.kind === "order") {
    const steps = question.steps ?? [];
    if (!Array.isArray(given) || given.length !== steps.length) return 0;
    const place = new Map(given.map((step, at) => [step, at]));
    let inOrder = 0;
    let pairs = 0;
    for (const [at, first] of steps.entries()) {
      for (const later of steps.slice(at + 1)) {
        pairs += 1;
        if ((place.get(first) ?? 0) < (place.get(later) ?? 0)) inOrder += 1;
      }
    }
    return pairs === 0 ? 0 : inOrder / pairs;
  }
  if (Array.isArray(given)) return 0;
  if (question.kind === "choice") {
    // An option is given as its text, or its figure's stem when it is one (M6FA.3).
    const said = (option: { text: string; figure?: string | null }) => option.figure || option.text;
    return question.options?.some((option) => option.right && said(option) === given) ? 1 : 0;
  }
  if (question.kind === "sequence") {
    const key = question.exact ? (text: string) => text.trim() : loose;
    const forms = [String(question.answer ?? ""), ...question.accept].map(key);
    return given.trim() !== "" && forms.includes(key(given)) ? 1 : 0;
  }
  const { answer, tolerance } = question;
  if (typeof answer !== "number") return 0;
  const near = (value: number) => Math.abs(value - answer) <= (tolerance ?? 0) + 1e-9;
  return readings(given).some(near) ? 1 : 0;
}

export const isRight = (question: Gradable, given: Given, figure?: FigureOut): boolean =>
  score(question, given, figure) === 1;

/** The pairs an order got right, for its feedback: "3 of 6 pairs in order." */
export function pairsInOrder(question: QuestionOut, given: string[]): [number, number] {
  const n = (question.steps ?? []).length;
  const pairs = (n * (n - 1)) / 2;
  return [Math.round(score(question, given) * pairs), pairs];
}
