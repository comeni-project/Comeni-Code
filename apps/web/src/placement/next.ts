// Which stop placement asks about next (M8.3 P2, P3). Pure: no React, no fetch.
//
// It walks the route's needs only to choose a question. The route a learner sees is always the
// weaver's, asked for again once a topic is known.
import type { RouteOut, StopOut } from "../api/schema";

export const LEVELS = ["first-steps", "foundations", "introductory", "intermediate", "advanced"];

/** The fewest questions that always settle a topic, best of three. */
export const ASKS = 3;

export type Answer = "right" | "wrong" | "unsure";
/** What was answered about each topic in this sitting, in order. */
export type Said = ReadonlyMap<string, readonly Answer[]>;

/** Best of three: two right and it is known; two wrong, or one "I don't know", and it is kept. */
export function settled(answers: readonly Answer[]): "known" | "kept" | null {
  const count = (answer: Answer) => answers.filter((given) => given === answer).length;
  if (count("unsure") > 0 || count("wrong") >= 2) return "kept";
  return count("right") >= 2 ? "known" : null;
}

/** The stops reached from `from` through the stops that need them, `from` included. */
function needing(route: RouteOut, from: ReadonlySet<string>): Set<string> {
  const reached = new Set(from);
  const stops = new Map(route.stops.map((stop) => [stop.id, stop]));
  const walk = [...from];
  for (let id = walk.pop(); id !== undefined; id = walk.pop()) {
    for (const by of stops.get(id)?.needed_by ?? []) {
      if (reached.has(by.id)) continue;
      reached.add(by.id);
      walk.push(by.id);
    }
  }
  return reached;
}

/** The stops that can still be asked about, in route order. Someone without a topic is not asked
 * about what needs it. */
export function askable(route: RouteOut, said: Said): StopOut[] {
  const done = (id: string) => settled(said.get(id) ?? []);
  const stuck = new Set(route.stops.map((stop) => stop.id).filter((id) => done(id) === "kept"));
  const kept = needing(route, stuck);
  return route.stops.filter(
    (stop) =>
      !route.goals.includes(stop.id) &&
      (stop.exam ?? 0) >= ASKS &&
      !kept.has(stop.id) &&
      done(stop.id) === null,
  );
}

/** The stops left on the route if `gone` were known: what still leads to a goal without it. */
function left(route: RouteOut, gone: string): Set<string> {
  const needs = new Map<string, string[]>();
  for (const stop of route.stops)
    for (const by of stop.needed_by) needs.set(by.id, [...(needs.get(by.id) ?? []), stop.id]);
  const on = new Set(route.goals);
  const walk = [...route.goals];
  for (let id = walk.pop(); id !== undefined; id = walk.pop()) {
    for (const need of needs.get(id) ?? []) {
      if (need === gone || on.has(need)) continue;
      on.add(need);
      walk.push(need);
    }
  }
  return on;
}

const rank = (stop: StopOut) => LEVELS.indexOf(stop.level);

/** The stop to ask about: the topic already begun; else, among the stops at or below the level
 * the learner chose (or the lowest there is, when that is higher), the one whose going would drop
 * the most, the first on the route when two would drop as many. */
export function next(route: RouteOut, said: Said, level: string): StopOut | null {
  const stops = askable(route, said);
  const begun = stops.find((stop) => said.has(stop.id));
  if (begun || stops.length === 0) return begun ?? null;
  const upTo = Math.max(LEVELS.indexOf(level), Math.min(...stops.map(rank)));
  let best: StopOut | null = null;
  let most = -1;
  for (const stop of stops.filter((one) => rank(one) <= upTo)) {
    const still = left(route, stop.id);
    const drops = stops.filter((one) => !still.has(one.id)).length;
    if (drops > most) [best, most] = [stop, drops];
  }
  return best;
}

/** What a learner may say they know: each level there is to ask about, named by its topics. */
export function choices(route: RouteOut): { level: string; titles: string[] }[] {
  const stops = askable(route, new Map());
  return LEVELS.map((level) => ({
    level,
    titles: stops
      .filter((stop) => stop.level === level)
      .slice(0, 3)
      .map((stop) => stop.title),
  })).filter((choice) => choice.titles.length > 0);
}
