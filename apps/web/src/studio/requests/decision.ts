// A decision being written on the chosen requests (S7): its reason, a merge target, a snooze time
// and a region, held by the page so a model's suggestion can fill it in; and what may be decided.
import { useState } from "react";
import type { ContentRequestOut, DecisionIn, LinkTargetOut, RequestState } from "../../api/schema";
import { LIVE_REQUESTS } from "../../api/vocabulary";
import { mergeText, readMergeTarget } from "../shared/refs";

export const among = (states: readonly RequestState[], state: string) =>
  (states as readonly string[]).includes(state);

export interface Draft {
  reason: string;
  target: string;
  until: string;
  region: string;
}

const EMPTY: Draft = { reason: "", target: "", until: "", region: "" };

/** The decision being written, a change to one part of it, and its reason cleared once sent. */
export function useDecisionDraft() {
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const set = (part: Partial<Draft>) => setDraft((now) => ({ ...now, ...part }));
  return { draft, set, sent: () => set({ reason: "" }) };
}

export type Action = DecisionIn["action"];
/** What each ruled decision needs before it may go, for its button and its key alike. */
export function mayDecide(draft: Draft, deciding: boolean) {
  const said = draft.reason.trim() !== "";
  return {
    accept: deciding,
    merge: deciding && said && draft.target !== "",
    decline: deciding && said,
    snooze: deciding && said && draft.until !== "",
  };
}

/** The decisions with rules of their own, as `mayDecide` names them (no list written again). */
export type Ruled = keyof ReturnType<typeof mayDecide>;

/** The decisions to send for the chosen requests, each as it was read. */
export function decisionsOf(
  picked: readonly ContentRequestOut[],
  action: Action,
  draft: Draft,
): DecisionIn[] {
  const merged = readMergeTarget(draft.target);
  return picked.map((row) => ({
    identity: row.public_id,
    version: row.version,
    action,
    reason: draft.reason,
    node_id: action === "merge" && merged?.kind === "node" ? merged.id : "",
    target_request: action === "merge" && merged?.kind === "request" ? merged.id : null,
    until: action === "snooze" && draft.until ? new Date(draft.until).toISOString() : null,
  }));
}

/** What a merge may name: indexed nodes with no draft; the open request's suggested requests the
 * live list does not hold; and every live request not chosen. As the page offered them. */
export function mergeChoices(
  nodes: readonly LinkTargetOut[],
  active: ContentRequestOut | undefined,
  /** Every live request, once read; until then, the page's own rows are offered. */
  live: readonly ContentRequestOut[] | undefined,
  rows: readonly ContentRequestOut[],
  chosen: readonly string[],
) {
  const requests = live ?? rows;
  return {
    nodes: nodes
      .filter((node) => !node.draft)
      .map((node) => ({ value: mergeText({ kind: "node", id: node.id }), name: node.title })),
    requests: [
      ...(active?.suggestions ?? [])
        .filter(
          (suggestion) =>
            suggestion.kind === "request" &&
            !(live ?? []).some((row) => row.public_id === suggestion.target),
        )
        .map((suggestion) => ({
          value: mergeText({ kind: "request", id: String(suggestion.target) }),
          name: String(suggestion.title ?? suggestion.target),
        })),
      ...requests
        .filter((row) => !chosen.includes(row.public_id) && among(LIVE_REQUESTS, row.state))
        .map((row) => ({
          value: mergeText({ kind: "request", id: row.public_id }),
          name: row.title,
        })),
    ],
  };
}
