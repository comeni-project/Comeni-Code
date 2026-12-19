// What a self-test showed of each topic (M8.7 spec, S4). Pure.
import type { Given } from "../exam/grade";
import type { Result } from "../learner/log";

/** One answer of a test; `given` is null for *I don't know*. */
export interface Answered {
  node: string;
  check: string;
  right: boolean;
  given: Given | null;
}

/** All right is solid, a third or fewer not yet, anything between shaky; null under two answers,
 * since one never decides. */
export function resultOf(right: readonly boolean[]): Result | null {
  if (right.length < 2) return null;
  const count = right.filter(Boolean).length;
  if (count === right.length) return "solid";
  return count * 3 <= right.length ? "not-yet" : "shaky";
}

const WORST: Result[] = ["not-yet", "shaky", "solid"];

/** Each topic's result, worst first, then in the order the test came to it. */
export function byTopic(answers: readonly Answered[]): { node: string; result: Result }[] {
  const topics = new Map<string, boolean[]>();
  for (const { node, right } of answers) topics.set(node, [...(topics.get(node) ?? []), right]);
  return [...topics]
    .flatMap(([node, right]) => {
      const result = resultOf(right);
      return result === null ? [] : [{ node, result }];
    })
    .sort((a, b) => WORST.indexOf(a.result) - WORST.indexOf(b.result));
}
