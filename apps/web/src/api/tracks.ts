// Connecting text and tracks (M7): a route's text for learners, S9's review, the catalogue.
import { getJson, sendJson } from "./client";
import type { NamedTrackOut, RouteBundleOut, WeaveReviewOut } from "./schema";

export const fetchTracks = (signal?: AbortSignal) =>
  getJson<NamedTrackOut[]>("/api/tracks", signal);

/** The route's one bundle of connecting text; the server makes it the first time it is asked. */
export const askRouteText = (goals: readonly string[], known: readonly string[]) =>
  sendJson<RouteBundleOut>("POST", "/api/routes/text", { goals, known });

export const fetchRouteText = (identity: string, signal?: AbortSignal) =>
  getJson<RouteBundleOut>(`/api/routes/text/${identity}`, signal);

export const fetchWeaveQueue = (signal?: AbortSignal) =>
  getJson<RouteBundleOut[]>("/api/studio/tracks", signal);

export const fetchWeaveReview = (identity: string, signal?: AbortSignal) =>
  getJson<WeaveReviewOut>(`/api/studio/tracks/${identity}`, signal);
