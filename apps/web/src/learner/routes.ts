// The routes a learner has open, from the log (M8.8 spec, H4). Pure.
import type { Entry, Event } from "./log";

/** One route, whatever order its goals are named in. */
export const routeKey = (goals: readonly string[]): string => [...goals].sort().join(",");

type Opened = { goals: string[]; open: boolean; at: string; id: string };

/** Each route's latest word, the latest first. */
function latest(entries: readonly Entry[]): Opened[] {
  const routes = new Map<string, Opened>();
  for (const entry of entries) {
    if (entry.kind !== "route" || entry.goals.length === 0) continue;
    const key = routeKey(entry.goals);
    const held = routes.get(key);
    if (held && (held.at > entry.at || (held.at === entry.at && held.id > entry.id))) continue;
    routes.set(key, { goals: entry.goals, open: entry.open, at: entry.at, id: entry.id });
  }
  return [...routes.values()].sort((a, b) =>
    a.at === b.at ? (a.id < b.id ? 1 : -1) : a.at < b.at ? 1 : -1,
  );
}

export const routesOf = (entries: readonly Entry[]): string[][] =>
  latest(entries)
    .filter((route) => route.open)
    .map((route) => route.goals);

/** What to write as a route is opened; null when it is the latest already. */
export function toOpen(goals: readonly string[], entries: readonly Entry[]): Event | null {
  const [last] = latest(entries).filter((route) => route.open);
  if (last && routeKey(last.goals) === routeKey(goals)) return null;
  return { kind: "route", goals: [...goals], open: true };
}

const TABS = 4;

/** The routes as tabs: the open one and the latest others, in the order they were begun. */
export function tabsOf(
  entries: readonly Entry[],
  open: readonly string[],
): { shown: string[][]; rest: string[][] } {
  const begun = new Map<string, number>();
  const inOrder = [...entries].sort((a, b) => (a.at === b.at ? 0 : a.at < b.at ? -1 : 1));
  for (const entry of inOrder) {
    if (entry.kind !== "route") continue;
    const key = routeKey(entry.goals);
    if (!begun.has(key)) begun.set(key, begun.size);
  }
  const others = routesOf(entries).filter((goals) => routeKey(goals) !== routeKey(open));
  const place = (goals: string[]) => begun.get(routeKey(goals)) ?? Number.POSITIVE_INFINITY;
  return {
    shown: [[...open], ...others.slice(0, TABS - 1)].sort((a, b) => place(a) - place(b)),
    rest: others.slice(TABS - 1),
  };
}
