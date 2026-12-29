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
/** Browser preview of explicit resolutions; the server validates the same choices on Save. */
export function resolved(
  proposal: ProposalOut,
  choices: Record<string, unknown>,
): Record<string, unknown> {
  let value = structuredClone(proposal.candidate ?? {});
  for (const c of proposal.conflicts) {
    const choice = choices[String(c.path)] as { choice?: string; value?: unknown } | undefined;
    if (!choice) throw new Error("Resolve every conflict before using these data.");
    const selected = Object.hasOwn(choice, "value") ? choice.value : c[String(choice.choice)];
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
    if (choice.choice && c[`${choice.choice}_present`] === false) delete parent[key];
    else parent[key] = selected;
  }
  return value;
}
