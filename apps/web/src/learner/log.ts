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
      check: string; // a try or exam question's id, or `problemCheck`
      right: boolean;
      hints: number; // how many were open when the answer was given
      misconception: string | null; // the misconception a wrong answer matched
      stepBack: string | null; // the node a learner was sent back to (M8.4)
    }
  | { kind: "shown"; check: string }
  | { kind: "known"; source: Source }
  | { kind: "forgotten" };

/** The check id a node's problem is answered under. Its kit is what it asks for, so another kit is
 * another problem, and new data for the same kit is the same one (issue 621). */
export const problemCheck = (kit: string): string => `problem:${kit}`;

/** The time to stamp on what comes after `entries`: now, or just past the latest of them when this
 * clock is behind it, so what was done last is always last (issue 619). */
export function nextTime(entries: readonly Entry[], now: Date = new Date()): Date {
  const latest = entries.reduce((most, entry) => Math.max(most, Date.parse(entry.at) || 0), 0);
  return new Date(Math.max(now.getTime(), latest + 1));
}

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

const text = (value: unknown): boolean => typeof value === "string" && value !== "";
const optional = (value: unknown): boolean => value === null || typeof value === "string";
const SOURCES: readonly unknown[] = [
  "checks",
  "own-word",
  "placement",
  "self-test",
] satisfies Source[];
const RESULTS: readonly unknown[] = ["solid", "shaky", "not-yet"] satisfies Result[];

type Fields = Record<string, unknown>;
// Each kind this app reads: the `v` it is written at, and what its fields must be.
const KINDS: Record<Entry["kind"], [v: number, holds: (entry: Fields) => boolean]> = {
  answer: [
    1,
    (e) =>
      text(e.check) &&
      typeof e.right === "boolean" &&
      typeof e.hints === "number" &&
      optional(e.misconception) &&
      optional(e.stepBack),
  ],
  shown: [1, (e) => text(e.check)],
  known: [1, (e) => SOURCES.includes(e.source)],
  forgotten: [1, () => true],
  unsure: [2, (e) => text(e.check)],
  tested: [3, (e) => RESULTS.includes(e.result)],
  route: [4, (e) => Array.isArray(e.goals) && e.goals.every(text) && typeof e.open === "boolean"],
};

// As `toISOString` writes one: the log is ordered by comparing times as text. An older server left
// the milliseconds out when there were none.
const TIME = /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z$/;

/** Whether this app can read an entry (self-hosting part 2, A5). The server keeps what it is given, so
 * a log may hold a newer app's kinds: they are left out here, and never deleted. */
export function readable(entry: unknown): entry is Entry {
  if (typeof entry !== "object" || entry === null) return false;
  const e = entry as Fields;
  if (typeof e.kind !== "string" || !Object.hasOwn(KINDS, e.kind)) return false;
  const [v, holds] = KINDS[e.kind as Entry["kind"]];
  const at = typeof e.at === "string" && TIME.test(e.at) && !Number.isNaN(Date.parse(e.at));
  return e.v === v && text(e.id) && text(e.node) && at && holds(e);
}
