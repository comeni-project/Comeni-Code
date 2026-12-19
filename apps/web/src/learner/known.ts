// What the log says a learner knows (M8.2 D2). Pure, and the only copy of the rule: the server
// stores the log and derives nothing.
import type { Entry, Result } from "./log";
import { PROBLEM } from "./log";

const KINDS = new Set(["answer", "shown", "known", "forgotten"]);

/** Entries this version of the app reads, in the order they happened: time, then id. */
function readable(entries: readonly Entry[]): Entry[] {
  return entries
    .filter((entry) => entry.v === 1 && KINDS.has(entry.kind))
    .sort((a, b) => (a.at === b.at ? (a.id < b.id ? -1 : 1) : a.at < b.at ? -1 : 1));
}

/** Each node's latest word: true when known, false when forgotten. */
function latestOf(entries: readonly Entry[]): Map<string, boolean> {
  const latest = new Map<string, boolean>();
  for (const entry of readable(entries)) {
    if (entry.kind === "known") latest.set(entry.node, true);
    else if (entry.kind === "forgotten") latest.set(entry.node, false);
  }
  return latest;
}

const told = (entries: readonly Entry[], word: boolean): Set<string> =>
  new Set([...latestOf(entries)].filter(([, isKnown]) => isKnown === word).map(([node]) => node));

/** The nodes whose latest `known` or `forgotten` entry is `known`. */
export const known = (entries: readonly Entry[]): Set<string> => told(entries, true);

/** Those whose latest is `forgotten`: a route takes them back (#549). */
export const forgotten = (entries: readonly Entry[]): Set<string> => told(entries, false);

/** Whether every one of `checks` has a right answer since the node was last forgotten. A check
 * whose answer was shown counts only once it is answered right after; hints are allowed. */
export function passed(
  checks: readonly string[],
  node: string,
  entries: readonly Entry[],
): boolean {
  if (checks.length === 0) return false;
  const right = new Set<string>();
  for (const entry of readable(entries)) {
    if (entry.node !== node) continue;
    if (entry.kind === "forgotten") right.clear();
    else if (entry.kind === "shown") right.delete(entry.check);
    else if (entry.kind === "answer" && entry.right) right.add(entry.check);
  }
  return checks.every((check) => right.has(check));
}

/** A node's checks: its try questions' ids, and the problem when it has one. */
export function checksOf(node: {
  questions: readonly { id: string }[];
  problem?: unknown;
}): string[] {
  const tries = node.questions.map((question) => question.id);
  return node.problem ? [...tries, PROBLEM] : tries;
}

/** Each topic's last self-test: when, and what it showed. */
export function lastTested(entries: readonly Entry[]): Map<string, { at: string; result: Result }> {
  const last = new Map<string, { at: string; result: Result }>();
  for (const entry of entries) {
    if (entry.kind !== "tested" || entry.at < (last.get(entry.node)?.at ?? "")) continue;
    last.set(entry.node, { at: entry.at, result: entry.result });
  }
  return last;
}
