// What Explore shows, worked out in the browser from the one answer it asked for (M8.9 spec). Pure.

import type { ExploreTopicOut, NamedTrackOut } from "../api/schema";
import { LEVELS } from "../api/vocabulary";
import { rankOf } from "../levels";

type Topics = readonly ExploreTopicOut[];
type Ids = ReadonlySet<string>;

const byId = (topics: Topics) => new Map(topics.map((topic) => [topic.id, topic]));

/** Every topic the goals need, stopping at what is held: the weaver's walk (code_weaver.weave). */
function walk(goals: Iterable<string>, topics: Map<string, ExploreTopicOut>, held: Ids): string[] {
  const reached: string[] = [];
  const seen = new Set<string>();
  const waiting = [...goals];
  for (let id = waiting.pop(); id !== undefined; id = waiting.pop()) {
    const topic = topics.get(id);
    if (seen.has(id) || topic === undefined) continue;
    seen.add(id);
    if (held.has(id)) continue;
    reached.push(id);
    waiting.push(...topic.needs);
  }
  return reached;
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
  topics: Topics,
  known: Ids,
  forgotten: Ids,
): Standing {
  const all = byId(topics);
  const whole = walk(track.goals, all, new Set());
  // A goal is always a stop, and so is a forgotten topic of the route (#549).
  const back = [...track.goals, ...whole.filter((id) => forgotten.has(id))];
  const held = new Set([...known].filter((id) => !back.includes(id)));
  const left = walk(back, all, held).filter((id) => !known.has(id));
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
  topics: Topics,
  words: string,
  level: string | null,
): NamedTrackOut[] {
  const all = byId(topics);
  return tracks.filter(
    (track) =>
      has([track.name, ...track.goals.map((goal) => all.get(goal)?.title)].join(" "), words) &&
      (level === null ||
        walk(track.goals, all, new Set()).some((id) => all.get(id)?.level === level)),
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
