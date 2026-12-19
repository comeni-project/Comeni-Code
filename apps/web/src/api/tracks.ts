// Connecting text and tracks (M7): a route's text for learners, S9's review; and Explore (M8.9).
import { getJson, sendJson } from "./client";
import type { ExploreOut, RouteBundleOut, WeaveReviewOut } from "./schema";

export const fetchExplore = (signal?: AbortSignal) => getJson<ExploreOut>("/api/explore", signal);

/** The goals' one bundle of connecting text, shared by every learner; the server makes it the
 * first time it is asked. A learner's known nodes are never sent (decisions spec D1). */
export const askRouteText = (goals: readonly string[]) =>
  sendJson<RouteBundleOut>("POST", "/api/routes/text", { goals });

export const fetchRouteText = (identity: string, signal?: AbortSignal) =>
  getJson<RouteBundleOut>(`/api/routes/text/${identity}`, signal);

export const fetchWeaveQueue = (signal?: AbortSignal) =>
  getJson<RouteBundleOut[]>("/api/studio/tracks", signal);

export const fetchWeaveReview = (identity: string, signal?: AbortSignal) =>
  getJson<WeaveReviewOut>(`/api/studio/tracks/${identity}`, signal);
