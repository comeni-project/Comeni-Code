// How right an answer is, by the rule code-schema's answers use (M4.5 spec, M4.8c spec M4Q.3):
// a choice at its right option, a number within its tolerance, a sequence by its forms (case and
// spaces aside unless exact), an order by the share of step pairs in order, a figure question by
// the selections its figure computes (M6FA.3). Only an order scores between 0 and 1. One rule per
// kind, in one table: a kind left out does not compile.
import type { ExamQuestion, FigureOut, TryQuestion } from "../api/schema";

export type Given = string | string[];

/** An answer as a try question or a drawn exam question holds it. */
export type Answer = TryQuestion["answer"];
/** And as an exam question holds it, which may be drawn by a kit first (M8.6). */
export type AnyAnswer = ExamQuestion["answer"];
export type Kind = Answer["kind"];
export type AnswerOf<K extends Kind> = Extract<Answer, { kind: K }>;

/** The kind of question an answer makes: a varied one's, the kind its kit draws (M8.6). */
export const asks = (answer: AnyAnswer): Kind =>
  answer.kind === "varied" ? (answer.answers as Kind) : answer.kind;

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

/** The selections a figure's task makes right, from what its component computed: what the
 * composer and Studio show before a question names the figure. */
export function accepted(record: FigureOut | undefined): string[][] {
  const answer = record?.derived.answer as { accept?: string[][] } | undefined;
  return answer?.accept ?? [];
}

/** An option is given as its text, or its figure's stem when it is one (M6FA.3). */
export const saidBy = (option: { text: string; figure?: string | null }): string =>
  option.figure || option.text;

const SCORES: { [K in Kind]: (answer: AnswerOf<K>, given: Given) => number } = {
  choice: (answer, given) =>
    !Array.isArray(given) && answer.options.some((o) => o.right && saidBy(o) === given) ? 1 : 0,
  number: (answer, given) => {
    if (Array.isArray(given)) return 0;
    const near = (value: number) =>
      Math.abs(value - answer.value) <= (answer.tolerance ?? 0) + 1e-9;
    return readings(given).some(near) ? 1 : 0;
  },
  sequence: (answer, given) => {
    if (Array.isArray(given)) return 0;
    const key = answer.exact ? (text: string) => text.trim() : loose;
    const forms = [answer.value, ...(answer.accept ?? [])].map(key);
    return given.trim() !== "" && forms.includes(key(given)) ? 1 : 0;
  },
  order: (answer, given) => {
    const { steps } = answer;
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
  },
  figure: (answer, given) => {
    if (!Array.isArray(given)) return 0;
    const picked = given.join(" ");
    return (answer.accept ?? []).some((selection) => selection.join(" ") === picked) ? 1 : 0;
  },
};

const path = (selection: readonly string[]) => selection.join(" → ");

const SAID: { [K in Kind]: (answer: AnswerOf<K>) => string } = {
  choice: (answer) => {
    const right = answer.options.find((option) => option.right);
    return right?.figure ? "the figure marked right" : (right?.text ?? "");
  },
  number: (answer) => (answer.unit ? `${answer.value} ${answer.unit}` : String(answer.value)),
  sequence: (answer) => answer.value,
  order: (answer) => path(answer.steps),
  figure: (answer) => (answer.accept ?? []).map(path).join(" or "),
};

/** The right answer, in words: what a page says once it is shown. */
export const rightAnswer = (answer: Answer): string =>
  (SAID[answer.kind] as (answer: Answer) => string)(answer);

/** How right `given` is, from 0 to 1. A question a kit has yet to draw is not answered. */
export function score(answer: AnyAnswer, given: Given): number {
  if (answer.kind === "varied") return 0;
  return (SCORES[answer.kind] as (answer: Answer, given: Given) => number)(answer, given);
}

export const isRight = (answer: AnyAnswer, given: Given): boolean => score(answer, given) === 1;

/** The pairs an order got right, for its feedback: "3 of 6 pairs in order." */
export function pairsInOrder(answer: AnswerOf<"order">, given: string[]): [number, number] {
  const n = answer.steps.length;
  const pairs = (n * (n - 1)) / 2;
  return [Math.round(score(answer, given) * pairs), pairs];
}
