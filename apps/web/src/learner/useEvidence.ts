// The evidence log in the pages (M8.2 D3, D5): read it, append to it, and keep it in step with
// the account. Every page reads one cache entry per owner; appending updates it in place.
import { skipToken, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo } from "react";
import { signOut } from "../api/auth";
import { queryKeys, useMe } from "../api/queries";
import { evidenceApi } from "./evidence";
import { forgotten as forgottenOf, known as knownOf } from "./known";
import { type Entry, type Event, entryOf, nextTime } from "./log";
import { learnerStore } from "./shared";
import { adoptSittings, dropSittings } from "./sitting";
import { flush, reconcile } from "./sync";

const CHANNEL = "code-learner";
const SEND_AFTER_MS = 2000;

let timer: ReturnType<typeof setTimeout> | undefined;

/** Send `owner`'s unsent entries two seconds after the last append. */
function sendSoon(owner: string) {
  clearTimeout(timer);
  timer = setTimeout(async () => {
    await flush(await learnerStore(), owner, evidenceApi);
  }, SEND_AFTER_MS);
}

function channel(): BroadcastChannel | null {
  return typeof BroadcastChannel === "undefined" ? null : new BroadcastChannel(CHANNEL);
}

type Me = ReturnType<typeof useMe>;

/** Whoever is signed in now; undefined while /api/me is asked, or when it never answered: an
 * unanswered question is not "signed out", which would drop an account's entries here (final
 * review). Once it has answered, a refresh that fails changes nobody (M8.7's review). */
function ownerOf(me: Me): string | null | undefined {
  return me.data === undefined ? undefined : (me.data.user?.public_id ?? null);
}

/** Whose log a page reads: when /api/me never answered, the signed-out one, so the page still works;
 * only the reconciler waits for a real answer. */
function useOwner(): string | null | undefined {
  const me = useMe();
  return me.isLoadingError ? null : ownerOf(me);
}

export function useEvidence(): {
  entries: Entry[];
  known: ReadonlySet<string>;
  append(node: string, event: Event): void;
  /** Whether the log has been read: until then, nothing is known yet, whoever is here. */
  ready: boolean;
  /** Whose log it is: an account, or null when signed out. */
  owner: string | null;
} {
  const owner = useOwner();
  const client = useQueryClient();
  const key = queryKeys.evidence(owner ?? null);
  const query = useQuery({
    queryKey: key,
    // A log that cannot be read is an empty one: the page still works, with nothing known.
    queryFn: async () => {
      try {
        return await (await learnerStore()).owned(owner ?? null);
      } catch {
        return [];
      }
    },
    enabled: owner !== undefined,
    staleTime: Number.POSITIVE_INFINITY,
  });
  const entries = useMemo(() => query.data ?? [], [query.data]);
  const known = useMemo(() => knownOf(entries), [entries]);
  const append = useCallback(
    (node: string, event: Event) => {
      const who = owner ?? null;
      const held = client.getQueryData<Entry[]>(queryKeys.evidence(who)) ?? [];
      const entry = { ...entryOf(node, event, nextTime(held)), owner: who, sent: false };
      client.setQueryData(queryKeys.evidence(who), (old: Entry[] | undefined) => [
        ...(old ?? []),
        entry,
      ]);
      void (async () => {
        await (await learnerStore()).add([entry]);
        const other = channel();
        other?.postMessage("changed");
        other?.close();
        if (who !== null) sendSoon(who);
      })();
    },
    [client, owner],
  );
  return { entries, known, append, ready: query.isSuccess, owner: owner ?? null };
}

/** Whether the log holds what the account's other browsers wrote, or cannot be brought in step. */
export function useSynced(): boolean {
  const me = useMe();
  const { data } = useQuery({
    queryKey: queryKeys.evidenceSynced(ownerOf(me) ?? null),
    queryFn: skipToken,
  });
  return data === true || me.isLoadingError;
}

/** Mounted once beside the routes: reconciles when who is signed in, or the server's newest
 * entry, changes; sends as the page is hidden; hears other tabs. */
export function EvidenceSync() {
  const me = useMe();
  const client = useQueryClient();
  const owner = ownerOf(me);
  const serverSeq = me.data?.evidence_seq ?? null;
  useSynced(); // watched for as long as the app is open, so the mark is never collected

  useEffect(() => {
    if (owner === undefined) return;
    if (owner !== null) adoptSittings(owner);
    let current = true;
    void (async () => {
      try {
        await reconcile(await learnerStore(), owner, serverSeq, evidenceApi);
      } catch {
        // The store refused: go on with what can be read, and the next reconcile tries again.
      }
      if (!current) return;
      await client.invalidateQueries({ queryKey: queryKeys.everyEvidence });
      client.setQueryData(queryKeys.evidenceSynced(owner), true);
    })();
    return () => {
      current = false;
    };
  }, [client, owner, serverSeq]);

  useEffect(() => {
    if (!owner) return;
    const hidden = async () => {
      if (document.visibilityState === "hidden") {
        await flush(await learnerStore(), owner, evidenceApi, true);
      }
    };
    document.addEventListener("visibilitychange", hidden);
    return () => document.removeEventListener("visibilitychange", hidden);
  }, [owner]);

  useEffect(() => {
    const heard = channel();
    if (heard === null) return;
    heard.onmessage = () => void client.invalidateQueries({ queryKey: queryKeys.everyEvidence });
    return () => heard.close();
  }, [client]);

  return null;
}

/** Send what is unsent, then sign out (M8.2 D5). A send that fails keeps the entries, still the
 * account's and hidden from whoever comes next, for its next sign-in here. */
export async function signOutAfterSending(owner: string | null): Promise<void> {
  clearTimeout(timer);
  if (owner !== null) await flush(await learnerStore(), owner, evidenceApi);
  await signOut();
  if (owner !== null) dropSittings(owner);
}

/** Deleting the account deletes its entries from this browser too. */
export async function forgetAccount(owner: string): Promise<void> {
  await (await learnerStore()).forget(owner);
  dropSittings(owner);
}

/** What a page treats as known: the URL's, then what the log adds, so shared links keep working.
 * Links a page writes carry only the URL's own (M8.2 D2). */
export function useKnown(urlKnown: readonly string[]): string[] {
  const { known } = useEvidence();
  return useMemo(
    () => [...urlKnown, ...[...known].filter((id) => !urlKnown.includes(id)).sort()],
    [urlKnown, known],
  );
}

/** What a page's route takes back: forgotten by the log, and not called known by the URL (#549). */
export function useForgotten(urlKnown: readonly string[]): string[] {
  const { entries } = useEvidence();
  return useMemo(
    () => [...forgottenOf(entries)].filter((id) => !urlKnown.includes(id)).sort(),
    [urlKnown, entries],
  );
}
