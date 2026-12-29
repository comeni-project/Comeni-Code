// Skeletons (M7, S18): outline imports and one import's stubs.
import { getJson, sendJson } from "./client";
import type { SkeletonOut, StubMapping } from "./schema";

export const fetchSkeletons = (signal?: AbortSignal) =>
  getJson<SkeletonOut[]>("/api/studio/skeletons", signal);

export const fetchSkeleton = (identity: string, signal?: AbortSignal) =>
  getJson<SkeletonOut>(`/api/studio/skeletons/${identity}`, signal);

/** An outline imported, its stubs and needs then proposed by the model (S18). */
export const importSkeleton = (body: {
  kind: string;
  url: string;
  version: string;
  licence: string;
  outline: string;
  rights: boolean;
}) => sendJson<SkeletonOut>("POST", "/api/studio/skeletons", body);

/** The chosen stubs sent to Requests as they are mapped, with the reviewer's note. */
export const sendSkeleton = (
  identity: string,
  body: { version: number; mappings: Record<string, StubMapping>; note: string },
) => sendJson<SkeletonOut>("POST", `/api/studio/skeletons/${identity}/send`, body);
