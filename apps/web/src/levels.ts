// The five content levels, lowest first (tutor spec T10): they describe a topic, never a learner.
import type { Level } from "./api/schema";

export const LEVELS: readonly Level[] = [
  "first-steps",
  "foundations",
  "introductory",
  "intermediate",
  "advanced",
];

/** A level's place, 0 at the lowest; -1 for a word that is not one. */
export const rankOf = (level: string): number => (LEVELS as readonly string[]).indexOf(level);
