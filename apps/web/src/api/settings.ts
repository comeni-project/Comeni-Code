// The Settings page's API (settings 1): operators only. Every change answers its whole state.
import { getJson, sendJson } from "./client";
import type { GitHubIn, GitHubOut, NewAppOut, SettingsOut } from "./schema";

const SETTINGS = "/api/studio/settings";
const GITHUB = "/api/studio/github";

export const fetchSettings = (signal?: AbortSignal) => getJson<SettingsOut>(SETTINGS, signal);
export const keepSetting = (key: string, value: string) =>
  sendJson<SettingsOut>("PUT", `${SETTINGS}/${encodeURIComponent(key)}`, { value });

export const fetchGitHub = (signal?: AbortSignal) => getJson<GitHubOut>(GITHUB, signal);
export const linkGitHub = (body: GitHubIn) => sendJson<GitHubOut>("PUT", GITHUB, body);
export const unlinkGitHub = () => sendJson<GitHubOut>("DELETE", GITHUB);
export const checkGitHub = () => sendJson<GitHubOut>("POST", `${GITHUB}/check`, {});
export const newGitHubApp = (repository: string) =>
  sendJson<NewAppOut>("POST", `${GITHUB}/new`, { repository });
export const madeGitHubApp = (code: string, state: string) =>
  sendJson<GitHubOut>("POST", `${GITHUB}/made`, { code, state });
