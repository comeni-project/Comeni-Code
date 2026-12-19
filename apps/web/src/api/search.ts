// GET /api/search (M3P2.4): the candidate goals for what someone typed.

import { getJson } from "./client";
import type { ResultOut, SearchOut } from "./schema";

export const SEARCH_LIMIT = 10;

export function searchUrl(words: string, limit = SEARCH_LIMIT): string {
  const query = new URLSearchParams({ q: words, limit: String(limit) });
  return `/api/search?${query}`;
}

export const fetchSearch = (words: string, signal?: AbortSignal): Promise<SearchOut> =>
  getJson<SearchOut>(searchUrl(words), signal);

/** As many topics as one question may name. */
const TOPICS = 100;

/** These topics as search gives them; one that is gone is left out (M8.8). */
export async function fetchTopics(
  ids: readonly string[],
  signal?: AbortSignal,
): Promise<ResultOut[]> {
  const asked: Promise<ResultOut[]>[] = [];
  for (let from = 0; from < ids.length; from += TOPICS) {
    const nodes = ids.slice(from, from + TOPICS).map((id) => ["node", id]);
    asked.push(getJson(`/api/topics?${new URLSearchParams(nodes)}`, signal));
  }
  return (await Promise.all(asked)).flat();
}
