import type { ExploreTopicOut, Level, NamedTrackOut } from "../api/schema";

const topic = (
  id: string,
  title: string,
  region: string,
  level: Level,
  minutes: number,
  ...needs: string[]
): ExploreTopicOut => ({
  id,
  title,
  claim: `What ${title} is about.`,
  level,
  minutes,
  region: { id: region.toLowerCase(), name: region },
  needs,
});

/** Nine topics of three subjects: salmon needs alignment, tpm and em; em needs likelihood. */
export const TOPICS: ExploreTopicOut[] = [
  topic("dna", "DNA", "Biology", "first-steps", 10),
  topic("splicing", "Splicing", "Biology", "foundations", 10, "dna"),
  topic("kmers", "k-mers", "Sequences", "foundations", 8, "dna"),
  topic("alignment", "Alignment", "Sequences", "introductory", 12, "kmers"),
  topic("probability", "Probability", "Statistics", "first-steps", 10),
  topic("likelihood", "Likelihood", "Statistics", "foundations", 10, "probability"),
  topic("em", "The EM algorithm", "Statistics", "intermediate", 15, "likelihood"),
  topic("tpm", "TPM", "Sequences", "introductory", 10, "splicing"),
  topic("salmon", "Salmon", "Sequences", "intermediate", 15, "alignment", "tpm", "em"),
];

export const track = (name: string, ...goals: string[]): NamedTrackOut => ({
  public_id: name,
  bundle_id: name,
  name,
  goals,
});
