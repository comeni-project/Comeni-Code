// What a drafting proposal's page works out without asking: the working copy's digest, a value as
// text, and the value the chosen resolutions make (the server checks the same on Save).
import type { ProposalOut } from "../../api/schema";

export async function copyDigest(text: string) {
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(hash), (n) => n.toString(16).padStart(2, "0")).join("");
}

/** A value as a person reads it: its text, its formula, or each field. */
export function readable(value: unknown): string {
  if (typeof value === "string") return value;
  if (value && typeof value === "object" && "markdown" in value) return String(value.markdown);
  if (value && typeof value === "object" && "tex" in value) return String(value.tex);
  if (value && typeof value === "object")
    return Object.entries(value)
      .map(
        ([key, v]) => `${key}: ${typeof v === "object" ? JSON.stringify(v, null, 2) : String(v)}`,
      )
      .join("\n\n");
  return String(value);
}
const SIDES = new Set(["human", "model", "base"]);

/** Browser preview of explicit resolutions, by the server's rule (`assist._replay.resolve`; their
 * shared cases are tests/fixtures/resolution-cases.json): every conflict resolved and nothing
 * else; each by a recorded side (taken first) or by exactly a value; an absent side removes. */
export function resolved(
  proposal: ProposalOut,
  choices: Record<string, unknown>,
): Record<string, unknown> {
  const paths = proposal.conflicts.map((c) => String(c.path));
  const named = Object.keys(choices);
  if (named.length !== paths.length || !named.every((path) => paths.includes(path)))
    throw new Error("Resolve every conflict, and only those, before using these data.");
  let value = structuredClone(proposal.candidate ?? {});
  for (const c of proposal.conflicts) {
    const choice = choices[String(c.path)] as Record<string, unknown> | undefined;
    let selected: unknown;
    let present = true;
    if (typeof choice?.choice === "string" && SIDES.has(choice.choice)) {
      selected = c[choice.choice];
      present = c[`${choice.choice}_present`] !== false;
    } else if (choice !== undefined && Object.keys(choice).length === 1 && "value" in choice) {
      selected = choice.value;
    } else {
      throw new Error("Choose a recorded side or supply an explicit value.");
    }
    if (c.path === "") {
      value = selected as Record<string, unknown>;
      continue;
    }
    const path = String(c.path)
      .split("/")
      .slice(1)
      .map((p) => p.replaceAll("~1", "/").replaceAll("~0", "~"));
    let parent = value;
    for (const key of path.slice(0, -1)) parent = parent[key] as Record<string, unknown>;
    const key = path.at(-1) as string;
    if (present) parent[key] = selected;
    else delete parent[key];
  }
  return value;
}
