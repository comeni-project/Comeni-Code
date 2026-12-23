// The five content levels (tutor spec T10): they describe a topic, never a learner.
import { LEVELS } from "../api/vocabulary";

/** A level's place, 0 at the lowest; -1 for a word that is not one. */
export const rankOf = (level: string): number => (LEVELS as readonly string[]).indexOf(level);
