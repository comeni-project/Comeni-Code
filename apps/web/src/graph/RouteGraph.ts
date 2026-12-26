// The web's one needs graph (part 11 spec, W3; one-representation spec, N5). The weaver walks the
// same graph in Python; both run tests/fixtures/needs-cases.json, so the two cannot drift.
//
// Per node (computed once, kept): what it needs, what needs it, its depth. Per question (computed
// when asked): what a set of ids needs, never walking into what is held, and what needs them.
import type { ExploreTopicOut, RouteOut } from "../api/schema";

export class NeedsCycle extends Error {
  readonly at: string;

  constructor(at: string) {
    super(`The needs go round at ${at}.`);
    this.at = at;
  }
}

/** The graph each answer was built into: an answer is the same object until it changes, so every
 * page and rule that asks of one route shares one graph. */
const BUILT = new WeakMap<object, RouteGraph>();

export class RouteGraph {
  private readonly needing = new Map<string, readonly string[]>();
  private readonly needers = new Map<string, readonly string[]>();
  private readonly depths = new Map<string, number>();

  private constructor(pairs: readonly (readonly [string, readonly string[]])[]) {
    const ids = new Set(pairs.map(([id]) => id));
    const users = new Map<string, string[]>(pairs.map(([id]) => [id, []]));
    for (const [id, needs] of pairs) {
      this.needing.set(id, needs);
      for (const need of needs) if (ids.has(need)) users.get(need)?.push(id);
    }
    for (const [id, by] of users) this.needers.set(id, by);
  }

  /** A route's stops, in its order: who needs each is what the server sends, inverted here. */
  static ofRoute(route: RouteOut): RouteGraph {
    const kept = BUILT.get(route);
    if (kept !== undefined) return kept;
    const needs = new Map(route.stops.map((stop) => [stop.id, [] as string[]]));
    for (const stop of route.stops) {
      for (const by of stop.needed_by) needs.get(by.id)?.push(stop.id);
    }
    const made = new RouteGraph(route.stops.map((stop) => [stop.id, needs.get(stop.id) ?? []]));
    BUILT.set(route, made);
    return made;
  }

  /** The index's topics, each with the topics it needs. */
  static ofTopics(topics: readonly ExploreTopicOut[]): RouteGraph {
    const kept = BUILT.get(topics);
    if (kept !== undefined) return kept;
    const made = new RouteGraph(topics.map((topic) => [topic.id, topic.needs]));
    BUILT.set(topics, made);
    return made;
  }

  has(id: string): boolean {
    return this.needing.has(id);
  }

  /** What `id` needs, in its order. */
  needs(id: string): readonly string[] {
    return this.needing.get(id) ?? [];
  }

  /** What needs `id`, in the graph's order. */
  neededBy(id: string): readonly string[] {
    return this.needers.get(id) ?? [];
  }

  /** One past the deepest thing it needs; nothing needed is depth 0. */
  depth(id: string): number {
    return this.deepest(id, new Set());
  }

  private deepest(id: string, path: Set<string>): number {
    const kept = this.depths.get(id);
    if (kept !== undefined) return kept;
    if (path.has(id)) throw new NeedsCycle(id);
    path.add(id);
    const found = this.needs(id)
      .filter((need) => this.has(need))
      .reduce((deepest, need) => Math.max(deepest, this.deepest(need, path) + 1), 0);
    path.delete(id);
    this.depths.set(id, found);
    return found;
  }

  /** The ids and everything they need, never walking into what is held; an asked id is never
   * held. The weaver's walk back (code_weaver.weave). */
  below(ids: Iterable<string>, held: ReadonlySet<string> = new Set()): Set<string> {
    const asked = [...ids];
    const stop = new Set([...held].filter((id) => !asked.includes(id)));
    const reached = new Set<string>();
    const waiting = [...asked];
    for (let id = waiting.pop(); id !== undefined; id = waiting.pop()) {
      if (reached.has(id) || stop.has(id) || !this.has(id)) continue;
      reached.add(id);
      waiting.push(...this.needs(id));
    }
    return reached;
  }

  /** A route to the goals for one learner: the weaver's rule (code_weaver.weave). `whole` is all
   * the goals need; `stops` holds what is known, but a goal is always a stop, and so is a forgotten
   * topic of the whole route, with what it needs and does not have (#549). */
  route(
    goals: readonly string[],
    known: ReadonlySet<string>,
    forgotten: ReadonlySet<string>,
  ): { whole: Set<string>; stops: Set<string> } {
    const whole = this.below(goals);
    const back = [...goals, ...[...whole].filter((id) => forgotten.has(id))];
    const stops = this.below(back, new Set([...known].filter((id) => !back.includes(id))));
    return { whole, stops };
  }

  /** The ids and everything that needs them. */
  above(ids: Iterable<string>): Set<string> {
    const reached = new Set<string>();
    const waiting = [...ids];
    for (let id = waiting.pop(); id !== undefined; id = waiting.pop()) {
      if (reached.has(id)) continue;
      reached.add(id);
      waiting.push(...this.neededBy(id));
    }
    return reached;
  }
}
