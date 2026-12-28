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

const path = (selection: readonly string[]) => selection.join(" → ");
const LETTERS = "ABCDE";
const letter = (at: number) => LETTERS[at] ?? String(at + 1);

/** An answer's key, in words: the mark it goes by where it has one (a choice's letter), what it
 * says, and how near is near enough (a number's tolerance). */
export interface Said {
  mark?: string;
  words: string;
  within?: string;
  /** The figure it is, when an option is one (M6FA.3): drawn beside its words. */
  figure?: string;
  /** What it is counted in, said after it where a page says units (a self-test's results). */
  unit?: string;
}

/** Everything a page asks of an answer, kind by kind: one record per kind, so a kind left out
 * does not compile (part 2 of the second audit, K4). */
interface Rules<K extends Kind> {
  /** How right `given` is, from 0 to 1, as a try question checks it (an option by what it says). */
  score: (answer: AnswerOf<K>, given: Given) => number;
  /** The right answer, as a try question says it once shown. */
  said: (answer: AnswerOf<K>) => string;
  /** The key, as Studio and a self-test's results say it. */
  key: (answer: AnswerOf<K>) => Said;
  /** What someone gave, in words: an option by its letter and its text. */
  given: (answer: AnswerOf<K>, given: Given | number) => Said;
  /** Right, and the misconception a wrong one reveals, as a test asks it (an option by its
   * place). */
  graded: (
    answer: AnswerOf<K>,
    given: Given | number,
  ) => { right: boolean; misconception: string | null };
  /** Whether what was typed can be read at all: a number that reads as none takes no try. */
  reads: (given: Given | number) => boolean;
  /** The figure it is answered by, when it is answered by working one (M6FA.3). */
  answeredBy: (answer: AnswerOf<K>) => string | null;
  /** Whether a kit's draw of it reads as text in a rationale: a choice's is an option. */
  told: boolean;
  /** What a question shows of it as it reads, for review's Changes: its options or steps, then
   * (after what a varied question is drawn by) its unit. */
  listed: (answer: AnswerOf<K>) => { lines: string[]; after: string[] };
  /** The figures its options are, by stem (M6FA.3). */
  optionFigures: (answer: AnswerOf<K>) => string[];
}

const typed = (given: Given | number) => (Array.isArray(given) ? given.join(" → ") : String(given));
const tried =
  <K extends Kind>(score: Rules<K>["score"]) =>
  (answer: AnswerOf<K>, given: Given | number) => ({
    right: score(answer, Array.isArray(given) ? given : String(given)) === 1,
    misconception: null,
  });

const RULES: { [K in Kind]: Rules<K> } = {
  choice: {
    score: (answer, given) =>
      !Array.isArray(given) && answer.options.some((o) => o.right && saidBy(o) === given) ? 1 : 0,
    said: (answer) => {
      const right = answer.options.find((option) => option.right);
      return right?.figure ? "the figure marked right" : (right?.text ?? "");
    },
    key: (answer) => {
      const at = answer.options.findIndex((option) => option.right);
      const right = answer.options[at];
      return {
        mark: letter(at),
        words: right?.text ?? "",
        ...(right?.figure ? { figure: right.figure } : {}),
      };
    },
    given: (answer, given) => {
      const at = Number(given);
      const option = answer.options[at];
      return {
        mark: letter(at),
        words: option?.text ?? "",
        ...(option?.figure ? { figure: option.figure } : {}),
      };
    },
    graded: (answer, given) => {
      const option = answer.options[Number(given)];
      const right = option?.right === true;
      return { right, misconception: right ? null : option?.misconception || null };
    },
    reads: () => true,
    answeredBy: () => null,
    told: false,
    listed: (answer) => ({
      lines: answer.options.map((option, at) => `${letter(at)} · ${option.text}`),
      after: [],
    }),
    optionFigures: (answer) => answer.options.flatMap((option) => option.figure ?? []),
  },
  number: {
    score: (answer, given) => {
      if (Array.isArray(given)) return 0;
      const near = (value: number) =>
        Math.abs(value - answer.value) <= (answer.tolerance ?? 0) + 1e-9;
      return readings(given).some(near) ? 1 : 0;
    },
    said: (answer) => (answer.unit ? `${answer.value} ${answer.unit}` : String(answer.value)),
    key: (answer) => ({
      words: answer.unit ? `${answer.value} ${answer.unit}` : String(answer.value),
      ...(answer.tolerance ? { within: `± ${answer.tolerance}` } : {}),
    }),
    given: (answer, given) => ({
      words: typed(given),
      ...(answer.unit ? { unit: answer.unit } : {}),
    }),
    graded: (answer, given) => tried(RULES.number.score)(answer, given),
    reads: (given) => readings(String(given)).length > 0,
    answeredBy: () => null,
    told: true,
    listed: (answer) => ({ lines: [], after: answer.unit ? [`in ${answer.unit}`] : [] }),
    optionFigures: () => [],
  },
  sequence: {
    score: (answer, given) => {
      if (Array.isArray(given)) return 0;
      const key = answer.exact ? (text: string) => text.trim() : loose;
      const forms = [answer.value, ...(answer.accept ?? [])].map(key);
      return given.trim() !== "" && forms.includes(key(given)) ? 1 : 0;
    },
    said: (answer) => answer.value,
    key: (answer) => ({ words: answer.value }),
    given: (_, given) => ({ words: typed(given) }),
    graded: (answer, given) => tried(RULES.sequence.score)(answer, given),
    reads: () => true,
    answeredBy: () => null,
    told: true,
    listed: () => ({ lines: [], after: [] }),
    optionFigures: () => [],
  },
  order: {
    score: (answer, given) => {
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
    said: (answer) => path(answer.steps),
    key: (answer) => ({ words: path(answer.steps) }),
    given: (_, given) => ({ words: typed(given) }),
    graded: (answer, given) => tried(RULES.order.score)(answer, given),
    reads: () => true,
    answeredBy: () => null,
    told: true,
    listed: (answer) => ({ lines: answer.steps.map((step) => `· ${step}`), after: [] }),
    optionFigures: () => [],
  },
  figure: {
    score: (answer, given) => {
      if (!Array.isArray(given)) return 0;
      const picked = given.join(" ");
      return (answer.accept ?? []).some((selection) => selection.join(" ") === picked) ? 1 : 0;
    },
    said: (answer) => (answer.accept ?? []).map(path).join(" or "),
    key: (answer) => ({ words: (answer.accept ?? []).map(path).join(" or ") }),
    given: (_, given) => ({ words: typed(given) }),
    graded: (answer, given) => tried(RULES.figure.score)(answer, given),
    reads: () => true,
    answeredBy: (answer) => answer.figure,
    told: true,
    listed: () => ({ lines: [], after: [] }),
    optionFigures: () => [],
  },
};

const rules = <K extends Kind>(answer: AnswerOf<K>): Rules<K> =>
  RULES[answer.kind] as unknown as Rules<K>;
const NOTHING: Said = { words: "" };

/** The right answer, in words: what a page says once it is shown. */
export const rightAnswer = (answer: Answer): string => rules(answer).said(answer);

/** The key as Studio and results say it; a question a kit has yet to draw has none. */
export const keyOf = (answer: AnyAnswer): Said =>
  answer.kind === "varied" ? NOTHING : rules(answer).key(answer);

/** What someone gave to `answer`, in words. */
export const givenOf = (answer: AnyAnswer, given: Given | number): Said =>
  answer.kind === "varied" ? { words: typed(given) } : rules(answer).given(answer, given);

/** As a test grades it: right, and the misconception a wrong option names. */
export const graded = (answer: AnyAnswer, given: Given | number) =>
  answer.kind === "varied"
    ? { right: false, misconception: null }
    : rules(answer).graded(answer, given);

/** Whether what was typed reads as an answer of `kind` at all. */
export const reads = (kind: Kind, given: Given | number): boolean => RULES[kind].reads(given);

/** The figure `answer` is answered by, if it is answered by working one. */
export const answeredBy = (answer: AnyAnswer): string | null =>
  answer.kind === "varied" ? null : rules(answer).answeredBy(answer);

/** Whether a question is answered by working its figure (M6FA.3). */
export const byItsFigure = (answer: AnyAnswer): boolean => answeredBy(answer) !== null;

/** Whether a kit drawing answers of `kind` says its answer as text (M8.6). */
export const told = (kind: Kind): boolean => RULES[kind].told;

/** The lines a question shows of its answer as it reads. */
export const listed = (answer: AnyAnswer): { lines: string[]; after: string[] } =>
  answer.kind === "varied" ? { lines: [], after: [] } : rules(answer).listed(answer);

/** The figures `answer`'s options are, by stem. */
export const optionFigures = (answer: AnyAnswer): string[] =>
  answer.kind === "varied" ? [] : rules(answer).optionFigures(answer);

/** How right `given` is, from 0 to 1. A question a kit has yet to draw is not answered. */
export function score(answer: AnyAnswer, given: Given): number {
  if (answer.kind === "varied") return 0;
  return rules(answer).score(answer, given);
}

export const isRight = (answer: AnyAnswer, given: Given): boolean => score(answer, given) === 1;

export function pairsInOrder(answer: AnswerOf<"order">, given: string[]): [number, number] {
  const n = answer.steps.length;
  const pairs = (n * (n - 1)) / 2;
  return [Math.round(score(answer, given) * pairs), pairs];
}
