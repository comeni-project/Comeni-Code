// A person's own account (M8.1 D4): read, rename, export, delete.
import { getJson, sendJson } from "./client";
import type { AccountOut } from "./schema";

export const fetchAccount = (signal?: AbortSignal) => getJson<AccountOut>("/api/account", signal);

export const renameAccount = (name: string) =>
  sendJson<AccountOut>("PATCH", "/api/account", { name });

/** The export is a download the browser follows, so the page links it. */
export const EXPORT_URL = "/api/account/export";

/** Deleting needs a recent sign-in (CA0113); the last active operator is refused (CA0108). */
export const deleteAccount = () => sendJson<void>("POST", "/api/account/delete", undefined, [204]);
