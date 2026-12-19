// What each stop of a route is to its learner, and which comes next (M8.8 spec, H2). Pure.
import type { RouteOut, StopOut } from "../api/schema";
import type { Entry } from "../learner/log";

/** `behind` is off the route with nobody having shown it known: only known topics needed it. */
export type State = "known" | "behind" | "next" | "ready" | "later";

/** The stops that nothing left on the route comes before, in route order. */
function startable(left: RouteOut, known: ReadonlySet<string>): StopOut[] {
  const needing = new Set(
    left.stops
      .filter((stop) => !known.has(stop.id))
      .flatMap((stop) => stop.needed_by.map((by) => by.id)),
  );
  return left.stops.filter((stop) => !known.has(stop.id) && !needing.has(stop.id));
}

/** The topic last worked on when it can go on, else the first that can start; null when done. */
export function upNext(
  left: RouteOut,
  known: ReadonlySet<string>,
  entries: readonly Entry[],
): StopOut | null {
  const ready = startable(left, known);
  let last: { stop: StopOut; at: string } | null = null;
  for (const entry of entries) {
    if (entry.kind !== "answer" && entry.kind !== "shown" && entry.kind !== "unsure") continue;
    const stop = ready.find((one) => one.id === entry.node);
    if (stop && (last === null || entry.at >= last.at)) last = { stop, at: entry.at };
  }
  return last?.stop ?? ready[0] ?? null;
}

/** Every stop of the whole route: `left` is the same route without what is known. */
export function statesOf(
  whole: RouteOut,
  left: RouteOut,
  known: ReadonlySet<string>,
  next: string | null,
): Map<string, State> {
  const here = new Set(left.stops.map((stop) => stop.id));
  const ready = new Set(startable(left, known).map((stop) => stop.id));
  return new Map(
    whole.stops.map(({ id }): [string, State] => {
      if (known.has(id) && (!here.has(id) || whole.goals.includes(id))) return [id, "known"];
      if (!here.has(id)) return [id, "behind"];
      return [id, id === next ? "next" : ready.has(id) ? "ready" : "later"];
    }),
  );
}
