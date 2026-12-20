// Which exam question to ask about a topic, and whether an answer is right (M8.3 P1, P5). Exam
// answers are not a secret in v1 (M4E.6), so the browser grades, by the rule a try question uses.
import type { ExamQuestion } from "../api/schema";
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
  pool: readonly ExamQuestion[],
  node: string,
  entries: readonly Entry[],
): ExamQuestion | null {
  const times = timesAsked(node, entries);
  const asked = (question: ExamQuestion) => times.get(question.id) ?? 0;
  return pool.reduce<ExamQuestion | null>(
    (best, question) => (best === null || asked(question) < asked(best) ? question : best),
    null,
  );
}

export function grade(
  question: ExamQuestion,
  given: Given,
): { right: boolean; misconception: string | null } {
  const { answer } = question;
  if (answer.kind === "choice") {
    const option = answer.options[Number(given)];
    const right = option?.right === true;
    return { right, misconception: right ? null : option?.misconception || null };
  }
  return {
    right: isRight(answer, Array.isArray(given) ? given : String(given)),
    misconception: null,
  };
}

/** What a self-test asks, of the kind the question is answered by. */
export function testAsk(question: ExamQuestion): TestAsk {
  const { answer } = question;
  const options = answer.kind === "choice" ? answer.options : [];
  return {
    stem: question.stem,
    kind: answer.kind === "varied" ? "choice" : answer.kind,
    options: options.map((option) => option.text),
    optionFigures: options.map((option) => option.figure ?? null),
    unit: answer.kind === "number" ? (answer.unit ?? "") : "",
    steps: answer.kind === "order" ? answer.steps : [],
    figure: answer.kind === "figure" ? answer.figure : null,
  };
}
