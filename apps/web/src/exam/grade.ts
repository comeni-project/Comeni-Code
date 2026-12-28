// Which exam question to ask about a topic, and whether an answer is right (M8.3 P1, P5). Exam
// answers are not a secret in v1 (M4E.6), so the browser grades, by the rule a try question uses.
import type { ExamQuestion } from "../api/schema";
import { graded } from "../body/grading";
import type { Entry, Given } from "../learner/log";
import type { TestAsk } from "../node/TestQuestion";

/** How an answer went; *I don't know* is neither right nor wrong. */
export type Answer = "right" | "wrong" | "unsure";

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

/** As a test grades it: an option by its place; right, and the misconception a wrong one names. */
export const grade = (
  question: ExamQuestion,
  given: Given,
): { right: boolean; misconception: string | null } => graded(question.answer, given);

/** What a self-test asks of the question: its stem and its answer, a varied one once drawn. */
export function testAsk(question: ExamQuestion): TestAsk {
  const { answer } = question;
  if (answer.kind === "varied") throw new Error(`${question.id} is asked once drawn`);
  return { stem: question.stem, answer };
}
