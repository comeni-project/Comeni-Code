// The evidence log's entries (M8.2 D1): what a learner did, appended and never rewritten. Pure:
// no React, no storage, no fetch. A new field or kind is a new `v`; readers accept every `v`
// ever written, so old entries are never migrated.

export type Source = "checks" | "own-word" | "placement" | "self-test";

/** An answer as a learner gave it: an option's place, a number, text, or steps. */
export type Given = number | string | string[];

/** What a self-test showed of a topic (M8.7 spec, S4). */
export type Result = "solid" | "shaky" | "not-yet";

/** What happened, before it is stamped with an id, a version and a time. */
export type Event =
  | { kind: "answer"; check: string; right: boolean; hints: number; misconception?: string | null }
  | { kind: "shown"; check: string }
  | { kind: "known"; source: Source }
  | { kind: "forgotten" }
  | { kind: "route"; goals: string[]; open: boolean } // opened, or taken off Home (M8.8 H4)
  | { kind: "tested"; result: Result } // at the end of a self-test (M8.7 S5)
  | { kind: "unsure"; check: string }; // "I don't know", said to an exam question (M8.3 P4)

type Stamp = { id: string; at: string; node: string };

/** One entry, as the browser writes it and the server keeps it. */
export type Entry = Stamp &
  (
    | ({ v: 1 } & EntryV1)
    | { v: 2; kind: "unsure"; check: string }
    | { v: 3; kind: "tested"; result: Result }
    | { v: 4; kind: "route"; goals: string[]; open: boolean }
  );

type EntryV1 =
  | {
      kind: "answer";
      check: string; // a try or exam question's id, or "problem"
      right: boolean;
      hints: number; // how many were open when the answer was given
      misconception: string | null; // the misconception a wrong answer matched
      stepBack: string | null; // the node a learner was sent back to (M8.4)
    }
  | { kind: "shown"; check: string }
  | { kind: "known"; source: Source }
  | { kind: "forgotten" };

/** The check id a node's problem is answered under. */
export const PROBLEM = "problem";

/** `event` about `node`, stamped now with a fresh id; tests pass the time and the id. */
export function entryOf(
  node: string,
  event: Event,
  now: Date = new Date(),
  id: string = crypto.randomUUID(),
): Entry {
  const stamp: Stamp = { id, at: now.toISOString(), node };
  if (event.kind === "unsure") return { ...stamp, v: 2, ...event };
  if (event.kind === "tested") return { ...stamp, v: 3, ...event };
  if (event.kind === "route") return { ...stamp, v: 4, ...event };
  return event.kind === "answer"
    ? { ...stamp, v: 1, misconception: null, ...event, stepBack: null }
    : { ...stamp, v: 1, ...event };
}
