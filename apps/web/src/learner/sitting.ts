// A self-test's place, kept in this browser as it goes (M8.7 spec, S3): one per account and goals.
// When storage is blocked it holds for the tab, silently, as the log does (M8.2).
import type { Given } from "./log";

/** One question a test asks: a topic and one of its exam questions. */
export interface Pick {
  node: string;
  check: string;
}

/** One answer of a test; `given` is null for *I don't know*. */
export interface Answered {
  node: string;
  check: string;
  right: boolean;
  given: Given | null;
}

export interface Sitting {
  v: 1;
  at: string; // when it was begun
  seed: string;
  length: number;
  topics: string[];
  picks: Pick[];
  answers: Answered[];
  /** Its results are recorded; it is kept so they can be read again. */
  done: boolean;
}

const PREFIX = "comeni.test:";
const tab = new Map<string, string>();

/** Whether a test's place is held only in this tab. */
export const heldInTab = (): boolean => tab.size > 0;

const accountKey = (owner: string | null) => `${PREFIX}${owner ?? ""}:`;
const keyOf = (owner: string | null, goals: readonly string[]) =>
  `${accountKey(owner)}${[...goals].sort().join(",")}`;

function read(key: string): string | null {
  // The tab holds a copy only when storage refused it, so it is the newer.
  const here = tab.get(key);
  if (here !== undefined) return here;
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, text: string) {
  try {
    window.localStorage.setItem(key, text);
    tab.delete(key);
  } catch {
    // Blocked or full. What is there is older, and a reload must not go back to it.
    drop(key);
    tab.set(key, text);
  }
}

function drop(key: string) {
  tab.delete(key);
  try {
    window.localStorage.removeItem(key);
  } catch {
    // Blocked: nothing was kept there.
  }
}

function keys(owner: string | null): string[] {
  const found = new Set(tab.keys());
  try {
    for (let at = 0; at < window.localStorage.length; at += 1) {
      const key = window.localStorage.key(at);
      if (key !== null) found.add(key);
    }
  } catch {
    // Blocked: only the tab's.
  }
  return [...found].filter((key) => key.startsWith(accountKey(owner)));
}

function parsed(key: string): Sitting | null {
  try {
    const held = JSON.parse(read(key) ?? "null") as Partial<Sitting> | null;
    const whole =
      held?.v === 1 &&
      typeof held.seed === "string" &&
      typeof held.at === "string" &&
      [held.topics, held.picks, held.answers].every(Array.isArray);
    return whole ? (held as Sitting) : null;
  } catch {
    return null;
  }
}

export const readSitting = (owner: string | null, goals: readonly string[]): Sitting | null =>
  parsed(keyOf(owner, goals));

export const keepSitting = (owner: string | null, goals: readonly string[], sitting: Sitting) =>
  write(keyOf(owner, goals), JSON.stringify(sitting));

/** Whether `one` is kept over `other`: an unfinished test over a finished, then the later. */
const over = (one: Sitting, other: Sitting | null): boolean =>
  other === null || (one.done === other.done ? one.at > other.at : other.done);

/** What was begun signed out becomes the account's at sign-in, as its answers do, unless the
 * account's own is the one to go on with. */
export function adoptSittings(owner: string) {
  for (const key of keys(null)) {
    const theirs = `${accountKey(owner)}${key.slice(accountKey(null).length)}`;
    const begun = parsed(key);
    if (begun !== null && over(begun, parsed(theirs))) write(theirs, JSON.stringify(begun));
    drop(key);
  }
}

/** An account's tests leave the browser with it. */
export function dropSittings(owner: string | null) {
  for (const key of keys(owner)) drop(key);
}
