// Requests (M7): a learner's receipt, and Studio's queue, its facets and its merge targets.
import { getJson } from "./client";
import type { ContentRequestOut, ReceiptOut, RequestFacetsOut } from "./schema";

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
  getJson<ContentRequestOut[]>(`${STUDIO}?state=&q=&offset=0`, signal);
