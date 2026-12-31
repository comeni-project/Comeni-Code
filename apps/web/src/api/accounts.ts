// Who is signed in, and what a role may do (M4.3 spec, M4A.1–M4A.4).

import { getJson } from "./client";
import type { MeOut, Role } from "./schema";
import { ROLES } from "./vocabulary";

export const ROLE_LABEL: Record<Role, string> = {
  author: "Author",
  reviewer: "Reviewer",
  operator: "Operator",
};

/** Whether a member holding `held` may do what `wanted` may: the web's one copy of the rule. */
export function canActAs(held: string, wanted: Role): boolean {
  const rank = ROLES.indexOf(held as Role);
  return rank >= 0 && rank >= ROLES.indexOf(wanted);
}

export const fetchMe = (signal?: AbortSignal) => getJson<MeOut>("/api/me", signal);
