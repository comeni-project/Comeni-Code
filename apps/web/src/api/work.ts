// Implementing (M7, S8): accepted requests as work, and what each member has on.
import { getJson, sendJson } from "./client";
import type { WorkerOut, WorkItemOut } from "./schema";

export const fetchWork = (signal?: AbortSignal) =>
  getJson<WorkItemOut[]>("/api/studio/implementing", signal);

export const fetchWorkers = (signal?: AbortSignal) =>
  getJson<WorkerOut[]>("/api/studio/implementing/team", signal);

/** The key Implementing's changes share, so the page knows one is under way (useIsMutating). */
export const WORK = ["work"] as const;

/** The chosen requests given to a writer or a reviewer, or to nobody (S8). */
export const assignWork = (body: {
  items: { identity: string; version: number }[];
  assignee: string | null;
  role: string;
}) => sendJson<unknown>("POST", "/api/studio/implementing/assign", body);

/** A draft opened for an accepted request, from its stub as the writer settles it. */
export const startWork = (
  identity: string,
  body: {
    version: number;
    node_id: string;
    claim: string;
    region: string;
    level: string;
    minutes: number;
  },
) => sendJson<unknown>("POST", `/api/studio/implementing/${identity}/start`, body);
