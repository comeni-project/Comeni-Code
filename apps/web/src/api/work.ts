// Implementing (M7, S8): accepted requests as work, and what each member has on.
import { getJson } from "./client";
import type { WorkerOut, WorkItemOut } from "./schema";

export const fetchWork = (signal?: AbortSignal) =>
  getJson<WorkItemOut[]>("/api/studio/implementing", signal);

export const fetchWorkers = (signal?: AbortSignal) =>
  getJson<WorkerOut[]>("/api/studio/implementing/team", signal);
