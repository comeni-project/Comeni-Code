// GET /api/nodes/{id} (M1P6.3, M3P1.4): one node, with its neighbours, resources and questions.

import { getJson } from "./client";
import type { ExamPoolOut, NodeOut, TopicPoolOut } from "./schema";

export const nodeUrl = (id: string): string => `/api/nodes/${encodeURIComponent(id)}`;

export const fetchNode = (id: string, signal?: AbortSignal): Promise<NodeOut> =>
  getJson<NodeOut>(nodeUrl(id), signal);

/** A node's exam pool, answers included: the browser grades (M8.3 P5). A question that varies is
 * drawn from the seed (M8.6). */
export const fetchExam = (id: string, seed: string, signal?: AbortSignal): Promise<ExamPoolOut> =>
  getJson<ExamPoolOut>(`${nodeUrl(id)}/exam?seed=${seed}`, signal);

/** Several nodes' pools, drawn from one seed: what a self-test is put together from (M8.7). */
export const fetchPools = (
  ids: readonly string[],
  seed: string,
  signal?: AbortSignal,
): Promise<TopicPoolOut[]> =>
  getJson<TopicPoolOut[]>(
    `/api/exam?${new URLSearchParams([...ids.map((id) => ["node", id]), ["seed", seed]])}`,
    signal,
  );
