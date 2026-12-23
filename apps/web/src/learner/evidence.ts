// The account's evidence log (M8.2 D4): send a batch, fetch what is newer than a seq.

import { getJson, sendJson } from "../api/client";
import { refusalOf } from "../api/refusal";
import type { PageOut, StoredOut } from "../api/schema";
import type { Entry } from "./log";
import { type EvidenceApi, RefusedEntry } from "./sync";

const URL = "/api/account/evidence";

export const evidenceApi: EvidenceApi = {
  send: async (entries, keepalive = false) => {
    try {
      return await sendJson<StoredOut>("POST", URL, { entries }, [], keepalive);
    } catch (error) {
      // CA0115 naming one entry: sync stops resending it (final review).
      const refusal = refusalOf(error as Error);
      if (refusal?.code === "CA0115" && refusal.entry !== null) {
        throw new RefusedEntry(refusal.entry);
      }
      throw error;
    }
  },
  fetch: async (after) => {
    const page = await getJson<PageOut>(`${URL}?after=${after}`);
    // The server hands back each entry as the browser wrote it.
    return { entries: page.entries as unknown as Entry[], next: page.next };
  },
};
