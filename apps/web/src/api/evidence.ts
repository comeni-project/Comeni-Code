// The account's evidence log (M8.2 D4): send a batch, fetch what is newer than a seq.
import type { Entry } from "../learner/log";
import type { EvidenceApi } from "../learner/sync";
import { getJson, sendJson } from "./client";
import type { PageOut, StoredOut } from "./schema";

const URL = "/api/account/evidence";

export const evidenceApi: EvidenceApi = {
  send: (entries, keepalive = false) =>
    sendJson<StoredOut>("POST", URL, { entries }, [], keepalive),
  fetch: async (after) => {
    const page = await getJson<PageOut>(`${URL}?after=${after}`);
    // The server hands back each entry as the browser wrote it.
    return { entries: page.entries as unknown as Entry[], next: page.next };
  },
};
