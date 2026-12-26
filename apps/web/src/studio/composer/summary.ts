// What a domain component computed, in words (M6.6a spec, M6DC.5): the Computed block under the
// settings and the Checks line *Computed from the reads*. Shown, never written; a general kit has
// none. Read from what the server derived for the working copy (part 8 spec, K5).
import type { Component } from "../../figures/schemas";

import { type Drawn, type Said, STUDIO_KITS } from "./kits";

/** What was worked out from the data, a line per value: none for a general kit, and none while
 * the data does not read (the alt text and caption are not the data's). */
export function summary(component: Component, drawn: Drawn | null): Said[] {
  const say = STUDIO_KITS[component].says;
  if (say === null || drawn === null) return [];
  return say(drawn.data as Record<string, unknown>, drawn.derived);
}

/** The Checks line's detail: the computed values in one sentence, or null for a general kit. */
export function headline(component: Component, drawn: Drawn | null): string | null {
  const said = summary(component, drawn);
  if (said.length === 0 || drawn === null) return null;
  const sentence = STUDIO_KITS[component].headline;
  return sentence
    ? sentence(said, drawn.derived)
    : said.map((s) => `${s.label} ${s.value}`).join("; ");
}
