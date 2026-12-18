// GET /api/nodes/{id} (M1P6.3, M3P1.4): one node, with its neighbours, resources and questions.

import { getJson } from "./client";
import type { ExamPoolOut, NodeOut } from "./schema";

export const nodeUrl = (id: string): string => `/api/nodes/${encodeURIComponent(id)}`;

export const fetchNode = (id: string, signal?: AbortSignal): Promise<NodeOut> =>
  getJson<NodeOut>(nodeUrl(id), signal);

/** A node's exam pool, answers included: the browser grades (M8.3 P5). */
export const fetchExam = (id: string, signal?: AbortSignal): Promise<ExamPoolOut> =>
  getJson<ExamPoolOut>(`${nodeUrl(id)}/exam`, signal);
