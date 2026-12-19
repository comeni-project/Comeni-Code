// Which topics a self-test covers and which questions it asks (M8.7 spec, S1, S2). Pure: the same
// stops, log, length and seed give the same test.
import type { StopOut, TopicPoolOut } from "../api/schema";
import { timesAsked } from "../exam/grade";
import type { Entry } from "../learner/log";
import { Rng } from "./rng";

export const LENGTHS = [10, 20, 30];
/** A smaller pool is left out of tests (CS0813). */
export const MIN_POOL = 4;
const LEAST = 2; // questions a topic, so that one never decides
const MOST = 4;

export interface Pick {
  node: string;
  check: string;
}

export const testable = (stops: readonly StopOut[]): StopOut[] =>
  stops.filter((stop) => (stop.exam ?? 0) >= MIN_POOL);

/** The lengths these stops can fill; all they have when that is fewer than the shortest. */
export function lengths(stops: readonly StopOut[]): number[] {
  const all = stops.reduce((sum, stop) => sum + Math.min(MOST, stop.exam ?? 0), 0);
  const filled = LENGTHS.filter((length) => length <= all);
  return filled.length > 0 || all === 0 ? filled : [all];
}

/** The topics to test: shaky ones, then those tested longest ago or never; ties by the seed. */
export function topics(
  stops: readonly StopOut[],
  entries: readonly Entry[],
  length: number,
  seed: string,
): string[] {
  const last = new Map<string, { at: string; shaky: boolean }>();
  for (const entry of entries) {
    if (entry.kind !== "tested" || entry.at < (last.get(entry.node)?.at ?? "")) continue;
    last.set(entry.node, { at: entry.at, shaky: entry.result === "shaky" });
  }
  const rank = (id: string) => {
    const when = last.get(id);
    return when?.shaky ? `0${when.at}` : `1${when?.at ?? ""}`;
  };
  return new Rng(seed)
    .shuffled(stops.map((stop) => stop.id))
    .sort((a, b) => (rank(a) < rank(b) ? -1 : rank(a) > rank(b) ? 1 : 0))
    .slice(0, Math.floor(length / LEAST));
}

/** How many questions each topic gets: two, then one more in turn until the test is full. */
function shares(pools: readonly TopicPoolOut[], length: number): number[] {
  const room = pools.map((pool) => Math.min(MOST, pool.questions.length));
  const given = room.map((most) => Math.min(LEAST, most));
  let left = length - given.reduce((sum, one) => sum + one, 0);
  for (let grew = true; left > 0 && grew; ) {
    grew = false;
    for (const [at, most] of room.entries()) {
      if (left === 0 || (given[at] as number) >= most) continue;
      given[at] = (given[at] as number) + 1;
      left -= 1;
      grew = true;
    }
  }
  return given;
}

/** The test's questions in the order they are asked: within a topic, those answered least; and no
 * topic twice in a row, unless only one is left. */
export function picks(
  pools: readonly TopicPoolOut[],
  entries: readonly Entry[],
  length: number,
  seed: string,
): Pick[] {
  const rng = new Rng(seed);
  const share = shares(pools, length);
  const left = pools.map((pool, at) => {
    const asked = timesAsked(pool.node, entries);
    const least = rng
      .shuffled(pool.questions.map((question) => question.id))
      .sort((a, b) => (asked.get(a) ?? 0) - (asked.get(b) ?? 0));
    return { node: pool.node, checks: least.slice(0, share[at]) };
  });
  const order: Pick[] = [];
  for (;;) {
    const open = left.filter((topic) => topic.checks.length > 0);
    if (open.length === 0) return order;
    const others = open.filter((topic) => topic.node !== order.at(-1)?.node);
    // The fullest goes first, so no topic is left over at the end with only itself to follow.
    const among = others.length > 0 ? others : open;
    const most = Math.max(...among.map((topic) => topic.checks.length));
    const fullest = among.filter((topic) => topic.checks.length === most);
    const next = fullest[rng.below(fullest.length)] as (typeof left)[number];
    order.push({ node: next.node, check: next.checks.shift() as string });
  }
}
