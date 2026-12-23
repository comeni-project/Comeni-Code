// What Explore shows, worked out in the browser from the one answer it asked for (M8.9 spec). Pure.

import type { ExploreTopicOut, NamedTrackOut } from "../api/schema";
import { LEVELS } from "../api/vocabulary";
import { rankOf } from "../common/levels";
import { RouteGraph } from "../graph/RouteGraph";

type Topics = readonly ExploreTopicOut[];
type Ids = ReadonlySet<string>;

/** The index's topics as Explore asks about them: by id, in list order, and as one needs graph.
 * Built once per answer, so no question walks the list again. */
export class Catalogue {
  readonly list: Topics;
  readonly graph: RouteGraph;
  private readonly byId: Map<string, ExploreTopicOut>;
  private readonly place: Map<string, number>;

  constructor(topics: Topics) {
    this.list = topics;
    this.graph = RouteGraph.ofTopics(topics);
    this.byId = new Map(topics.map((topic) => [topic.id, topic]));
    this.place = new Map(topics.map((topic, at) => [topic.id, at]));
  }

  get(id: string): ExploreTopicOut | undefined {
    return this.byId.get(id);
  }

  /** The topics of these ids, in list order. */
  pick(ids: Iterable<string>): ExploreTopicOut[] {
    return [...ids]
      .filter((id) => this.byId.has(id))
      .sort((a, b) => (this.place.get(a) ?? 0) - (this.place.get(b) ?? 0))
      .map((id) => this.byId.get(id) as ExploreTopicOut);
  }

  /** What a topic needs, and what needs it, in list order. */
  needs(id: string): ExploreTopicOut[] {
    return this.pick(this.graph.needs(id));
  }

  leadsTo(id: string): ExploreTopicOut[] {
    return this.pick(this.graph.neededBy(id));
  }
}

export interface Standing {
  total: number;
  /** The stops there is nothing left to do at, as Home's tabs count them (#554). */
  done: number;
  /** The minutes still to do, as the route page counts them. */
  minutes: number;
  levels: [string, string];
}

/** A track to one learner: how much of it is done, and how long is left. */
export function standing(
  track: NamedTrackOut,
  all: Catalogue,
  known: Ids,
  forgotten: Ids,
): Standing {
  const { graph } = all;
  const whole = [...graph.below(track.goals)];
  // A goal is always a stop, and so is a forgotten topic of the route (#549): the weaver's rule.
  const back = [...track.goals, ...whole.filter((id) => forgotten.has(id))];
  const held = new Set([...known].filter((id) => !back.includes(id)));
  const left = [...graph.below(back, held)].filter((id) => !known.has(id));
  const ranks = whole.map((id) => rankOf(all.get(id)?.level ?? ""));
  return {
    total: whole.length,
    done: whole.length - left.length,
    minutes: left.reduce((sum, id) => sum + (all.get(id)?.minutes ?? 0), 0),
    levels: [LEVELS[Math.min(...ranks)] ?? "", LEVELS[Math.max(...ranks)] ?? ""],
  };
}

/** Whether every word is somewhere in the text, in any order; "rna seq" finds "RNA-seq". */
function has(text: string, words: string): boolean {
  const held = text.toLowerCase();
  return words
    .toLowerCase()
    .split(/[\s-]+/)
    .every((word) => held.includes(word));
}

export const narrowTopics = (topics: Topics, words: string, level: string | null) =>
  topics.filter(
    (topic) =>
      (level === null || topic.level === level) &&
      has(`${topic.title} ${topic.claim} ${topic.region.name}`, words),
  );

/** By name or goals, and by a level when the track has a topic of it. */
export function narrowTracks(
  tracks: readonly NamedTrackOut[],
  all: Catalogue,
  words: string,
  level: string | null,
): NamedTrackOut[] {
  return tracks.filter(
    (track) =>
      has([track.name, ...track.goals.map((goal) => all.get(goal)?.title)].join(" "), words) &&
      (level === null ||
        [...all.graph.below(track.goals)].some((id) => all.get(id)?.level === level)),
  );
}

/** How many topics of each level the words find, in the levels' order. */
export function levelCounts(topics: Topics, words: string): number[] {
  const found = narrowTopics(topics, words, null);
  return LEVELS.map((level) => found.filter((topic) => topic.level === level).length);
}

export interface Subject {
  id: string;
  name: string;
  topics: ExploreTopicOut[];
}

/** The subjects in three columns, the largest first and each in the shortest. They are measured
 * closed, so opening a topic moves nothing but what is under it. */
export function columns(topics: Topics): Subject[][] {
  const subjects = new Map<string, Subject>();
  for (const topic of topics) {
    const { id, name } = topic.region;
    const subject = subjects.get(id) ?? { id, name, topics: [] };
    subject.topics.push(topic);
    subjects.set(id, subject);
  }
  const laid: { size: number; subjects: Subject[] }[] = [0, 1, 2].map(() => ({
    size: 0,
    subjects: [],
  }));
  for (const subject of [...subjects.values()].sort((a, b) => b.topics.length - a.topics.length)) {
    const shortest = laid.reduce((least, one) => (one.size < least.size ? one : least));
    shortest.subjects.push(subject);
    shortest.size += subject.topics.length + 2; // its heading and the gap under it
  }
  return laid.map((column) => column.subjects);
}
