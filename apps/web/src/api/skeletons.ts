// Skeletons (M7, S18): outline imports and one import's stubs.
import { getJson } from "./client";
import type { SkeletonOut } from "./schema";

export const fetchSkeletons = (signal?: AbortSignal) =>
  getJson<SkeletonOut[]>("/api/studio/skeletons", signal);

export const fetchSkeleton = (identity: string, signal?: AbortSignal) =>
  getJson<SkeletonOut>(`/api/studio/skeletons/${identity}`, signal);
