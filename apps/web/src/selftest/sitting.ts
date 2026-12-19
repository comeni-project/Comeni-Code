// A self-test's place, kept in this browser as it goes (M8.7 spec, S3): one per account and goals.
// When storage is blocked it holds for the tab, silently, as the log does (M8.2).
import type { Pick } from "./assemble";
import type { Answered } from "./results";

export interface Sitting {
  v: 1;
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

const accountKey = (owner: string | null) => `${PREFIX}${owner ?? ""}:`;
const keyOf = (owner: string | null, goals: readonly string[]) =>
  `${accountKey(owner)}${[...goals].sort().join(",")}`;

function read(key: string): string | null {
  try {
    return window.localStorage.getItem(key) ?? tab.get(key) ?? null;
  } catch {
    return tab.get(key) ?? null;
  }
}

function write(key: string, text: string) {
  try {
    window.localStorage.setItem(key, text);
    tab.delete(key);
  } catch {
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

export function readSitting(owner: string | null, goals: readonly string[]): Sitting | null {
  try {
    const held = JSON.parse(read(keyOf(owner, goals)) ?? "null") as Partial<Sitting> | null;
    const whole =
      held?.v === 1 &&
      typeof held.seed === "string" &&
      [held.topics, held.picks, held.answers].every(Array.isArray);
    return whole ? (held as Sitting) : null;
  } catch {
    return null;
  }
}

export const keepSitting = (owner: string | null, goals: readonly string[], sitting: Sitting) =>
  write(keyOf(owner, goals), JSON.stringify(sitting));

/** What was begun signed out becomes the account's at sign-in, as its answers do. */
export function adoptSittings(owner: string) {
  for (const key of keys(null)) {
    const text = read(key);
    if (text !== null) write(`${accountKey(owner)}${key.slice(accountKey(null).length)}`, text);
    drop(key);
  }
}

/** An account's tests leave the browser with it. */
export function dropSittings(owner: string | null) {
  for (const key of keys(owner)) drop(key);
}
