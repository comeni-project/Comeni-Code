// Which exam question to ask about a topic, and whether an answer is right (M8.3 P1, P5). Exam
// answers are not a secret in v1 (M4E.6), so the browser grades, by the rule a try question uses.
import type { ExamQuestionOut, FigureBlock, FigureOut } from "../api/schema";
import type { Entry } from "../learner/log";
import { isRight } from "../node/grading";
import type { TestAsk } from "../node/TestQuestion";

/** How an answer went; *I don't know* is neither right nor wrong. */
export type Answer = "right" | "wrong" | "unsure";

/** An answer as TestQuestion gives it: an option's place, a number, text, or steps. */
export type Given = number | string | string[];

/** How often this learner has answered each of a topic's exam questions, *I don't know* included. */
export function timesAsked(node: string, entries: readonly Entry[]): Map<string, number> {
  const times = new Map<string, number>();
  for (const entry of entries) {
    if (entry.node !== node || (entry.kind !== "answer" && entry.kind !== "unsure")) continue;
    times.set(entry.check, (times.get(entry.check) ?? 0) + 1);
  }
  return times;
}

/** The question this learner has answered least often, then the pool's order. */
export function pick(
  pool: readonly ExamQuestionOut[],
  node: string,
  entries: readonly Entry[],
): ExamQuestionOut | null {
  const times = timesAsked(node, entries);
  const asked = (question: ExamQuestionOut) => times.get(question.id) ?? 0;
  return pool.reduce<ExamQuestionOut | null>(
    (best, question) => (best === null || asked(question) < asked(best) ? question : best),
    null,
  );
}

/** A figure question is answered by the one figure its stem places (M6FA.3). */
function answering(question: ExamQuestionOut): string | null {
  if (question.kind !== "figure") return null;
  return question.stem.find((block): block is FigureBlock => block.kind === "figure")?.file ?? null;
}

export function grade(
  question: ExamQuestionOut,
  given: Given,
  figures: readonly FigureOut[],
): { right: boolean; misconception: string | null } {
  if (question.kind === "choice") {
    const option = question.options?.[Number(given)];
    const right = option?.right === true;
    return { right, misconception: right ? null : (option?.misconception ?? null) };
  }
  const figure = figures.find((record) => record.stem === answering(question));
  const said = Array.isArray(given) ? given : String(given);
  return { right: isRight(question, said, figure), misconception: null };
}

export function testAsk(question: ExamQuestionOut): TestAsk {
  return {
    stem: question.stem,
    kind: question.kind as TestAsk["kind"],
    options: question.options?.map((option) => option.text) ?? [],
    optionFigures: question.options?.map((option) => option.figure ?? null) ?? [],
    unit: question.unit ?? "",
    steps: question.steps ?? [],
    figure: answering(question),
  };
}
