// The People page's API (self-hosting part 5, A7 to A9): operators only.
import { getJson, sendJson } from "./client";
import type {
  AccessChangesOut,
  PasswordLinkOut,
  PeopleOut,
  PersonIn,
  PersonOut,
  RoleIn,
} from "./schema";

/** What the list is asked: which people, matching what, and which page of them. */
export interface PeopleAsked {
  role: "team" | "learner";
  find: string;
  page: number;
}

export const fetchPeople = ({ role, find, page }: PeopleAsked, signal?: AbortSignal) =>
  getJson<PeopleOut>(
    `/api/people?${new URLSearchParams({ role, q: find, page: String(page) })}`,
    signal,
  );

/** Changes older than `before`, of one account or of everyone. */
export const fetchChanges = (
  account: string | null,
  before: number | null,
  signal?: AbortSignal,
) => {
  const asked = new URLSearchParams();
  if (account !== null) asked.set("account", account);
  if (before !== null) asked.set("before", String(before));
  return getJson<AccessChangesOut>(`/api/people/changes?${asked}`, signal);
};

export const addPerson = (person: PersonIn) =>
  sendJson<PasswordLinkOut>("POST", "/api/people", person);

export const newPasswordLink = (id: string) =>
  sendJson<PasswordLinkOut>("POST", `/api/people/${id}/link`);

export const changeRole = (id: string, role: RoleIn["role"]) =>
  sendJson<PersonOut>("POST", `/api/people/${id}/role`, { role });

export const deactivate = (id: string) =>
  sendJson<PersonOut>("POST", `/api/people/${id}/deactivate`);

export const reactivate = (id: string) =>
  sendJson<PersonOut>("POST", `/api/people/${id}/reactivate`);

export const removePerson = (id: string) => sendJson<undefined>("POST", `/api/people/${id}/remove`);
