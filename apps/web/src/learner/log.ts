// The evidence log's entries (M8.2 D1): what a learner did, appended and never rewritten. Pure:
// no React, no storage, no fetch. A new field or kind is a new `v`; readers accept every `v`
// ever written, so old entries are never migrated.

export type Source = "checks" | "own-word";

/** What happened, before it is stamped with an id, a version and a time. */
export type Event =
  | { kind: "answer"; check: string; right: boolean; hints: number }
  | { kind: "shown"; check: string }
  | { kind: "known"; source: Source }
  | { kind: "forgotten" };

type Stamp = { id: string; v: 1; at: string; node: string };

/** One entry, as the browser writes it and the server keeps it. */
export type Entry = Stamp &
  (
    | {
        kind: "answer";
        check: string; // a try question's id, or "problem"
        right: boolean;
        hints: number; // how many were open when the answer was given
        misconception: string | null; // the misconception a wrong answer matched
        stepBack: string | null; // the node a learner was sent back to (M8.4)
      }
    | { kind: "shown"; check: string }
    | { kind: "known"; source: Source }
    | { kind: "forgotten" }
  );

/** The check id a node's problem is answered under. */
export const PROBLEM = "problem";

/** `event` about `node`, stamped now with a fresh id; tests pass the time and the id. */
export function entryOf(
  node: string,
  event: Event,
  now: Date = new Date(),
  id: string = crypto.randomUUID(),
): Entry {
  const stamp: Stamp = { id, v: 1, at: now.toISOString(), node };
  return event.kind === "answer"
    ? { ...stamp, ...event, misconception: null, stepBack: null }
    : { ...stamp, ...event };
}
