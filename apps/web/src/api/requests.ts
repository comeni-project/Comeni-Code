// Requests (M7): a learner's receipt, and Studio's queue, its facets and its merge targets.
import { getJson, sendJson } from "./client";
import type { ContentRequestOut, DecisionIn, ReceiptOut, RequestFacetsOut } from "./schema";

const STUDIO = "/api/studio/requests";

export const fetchReceipt = (receipt: string, signal?: AbortSignal) =>
  getJson<ReceiptOut>(`/api/requests/${receipt}`, signal);

/** One page of the queue; `query` is its filters as URL parameters. */
export const fetchRequests = (query: string, signal?: AbortSignal) =>
  getJson<ContentRequestOut[]>(`${STUDIO}?${query}`, signal);

export const fetchRequestFacets = (signal?: AbortSignal) =>
  getJson<RequestFacetsOut>(`${STUDIO}/facets`, signal);

/** Every live request's first page, the choices a merge may target. */
export const fetchRequestTargets = (signal?: AbortSignal) =>
  getJson<ContentRequestOut[]>(`${STUDIO}?q=&offset=0`, signal);

/** The key Requests' changes share, so the page knows one is under way (useIsMutating). */
export const DECIDING = ["requests"] as const;

/** Decisions on the chosen requests, each as it was read (its version): all or none (D3). */
export const decideRequests = (decisions: DecisionIn[]) =>
  sendJson<unknown>("POST", `${STUDIO}/decisions`, { decisions });

/** The chosen requests' region, set or cleared. */
export const setRequestRegion = (region: string, items: { identity: string; version: number }[]) =>
  sendJson<unknown>("POST", `${STUDIO}/region`, { region, items });

/** A request's model suggestions asked for again. */
export const regroupRequest = (identity: string) =>
  sendJson<unknown>("POST", `${STUDIO}/${identity}/grouping`, {});
