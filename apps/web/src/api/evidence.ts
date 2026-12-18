// The account's evidence log (M8.2 D4): send a batch, fetch what is newer than a seq.
import type { Entry } from "../learner/log";
import { type EvidenceApi, RefusedEntry } from "../learner/sync";
import { ApiUnreachable, getJson, sendJson } from "./client";
import type { EvidenceRefusedOut, PageOut, StoredOut } from "./schema";

const URL = "/api/account/evidence";

export const evidenceApi: EvidenceApi = {
  send: async (entries, keepalive = false) => {
    try {
      return await sendJson<StoredOut>("POST", URL, { entries }, [], keepalive);
    } catch (error) {
      // CA0115 naming one entry: sync stops resending it (final review).
      const body =
        error instanceof ApiUnreachable ? (error.body as Partial<EvidenceRefusedOut>) : null;
      if (body?.code === "CA0115" && typeof body.entry === "number") {
        throw new RefusedEntry(body.entry);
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
