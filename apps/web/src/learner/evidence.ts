// The account's evidence log (M8.2 D4): send a batch, fetch what is newer than a seq.

import { getJson, sendJson } from "../api/client";
import type { PageOut, StoredOut } from "../api/schema";
import type { Entry } from "./log";
import type { EvidenceApi } from "./sync";

const URL = "/api/account/evidence";

export const evidenceApi: EvidenceApi = {
  send: (account, entries, keepalive = false) =>
    sendJson<StoredOut>("POST", URL, { account, entries }, [], keepalive),
  fetch: async (account, after) => {
    const page = await getJson<PageOut>(`${URL}?account=${account}&after=${after}`);
    // As some browser wrote each: a newer one's may be of a kind this app cannot read (`readable`).
    return { ...page, entries: page.entries as unknown as Entry[] };
  },
};
