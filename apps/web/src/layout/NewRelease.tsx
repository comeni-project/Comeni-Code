// An open page moves to a new release by itself (self-hosting part 6, L7): once a link has been
// followed, the page it leads to is loaded from the server. Never under someone reading or typing,
// nor before what they did is saved, nor twice for one release.
import { type QueryClient, useQueryClient } from "@tanstack/react-query";
import { Component, type ReactNode, useEffect, useRef, useState } from "react";
import { useLocation, useNavigationType } from "react-router";
import { fetchMe } from "../api/accounts";
import { mayTry, newerRelease } from "../api/release";
import { keptHere } from "../learner/shared";
import { SECONDARY } from "./buttons";
import { reload } from "./leave";

/** After this long on a page, its reader may have begun something there. */
const SOON_MS = 1500;

const saved = (client: QueryClient, signal: AbortSignal) =>
  new Promise<void>((resolve) => {
    if (client.isMutating() === 0) return resolve();
    const stop = client.getMutationCache().subscribe(() => {
      if (client.isMutating() > 0) return;
      stop();
      resolve();
    });
    signal.addEventListener("abort", stop);
  });

/** Loads the page again for `release` when that loses nothing; false when it stays. */
async function move(
  release: number,
  client: QueryClient,
  left: AbortSignal,
  soon: () => boolean = () => true,
): Promise<boolean> {
  do {
    await saved(client, left);
    if (!(await keptHere())) return false;
  } while (client.isMutating() > 0); // begun while we asked
  if (left.aborted || !soon() || !mayTry(release)) return false;
  reload();
  return true;
}

export function MoveToNewRelease() {
  const { pathname } = useLocation();
  const how = useNavigationType();
  const client = useQueryClient();
  const at = useRef(pathname);
  /** When a link was last followed. A page that then corrects its own address is the same arrival. */
  const arrived = useRef<number | null>(null);
  useEffect(() => {
    if (pathname !== at.current && how !== "REPLACE") arrived.current = performance.now();
    at.current = pathname;
    const since = arrived.current;
    const release = newerRelease();
    if (release === null || since === null) return;
    const left = new AbortController();
    void move(release, client, left.signal, () => performance.now() - since <= SOON_MS);
    return () => left.abort();
  }, [pathname, how, client]);
  return null;
}

/** Studio's script could not be had. */
class NoScript extends Error {}

/** Studio's script. A new release takes the old one away, so a failure asks the API which release
 * this is; `StudioFailed` does the rest. */
export async function loadStudio<T>(load: () => Promise<T>): Promise<T> {
  try {
    return await load();
  } catch {
    await fetchMe().catch(() => {});
    throw new NoScript();
  }
}

/** Without Studio's script: the new release's page, where there is one, else plain words. */
function NoStudio() {
  const client = useQueryClient();
  const [stays, setStays] = useState(newerRelease() === null);
  useEffect(() => {
    const release = newerRelease();
    if (release === null) return;
    const left = new AbortController();
    void move(release, client, left.signal).then((going) => {
      if (!going && !left.signal.aborted) setStays(true);
    });
    return () => left.abort();
  }, [client]);
  if (!stays) return null;
  return (
    <main className="mx-auto flex max-w-2xl flex-col items-start gap-3 px-7 py-8">
      <h1 className="text-[22px] font-semibold">Studio could not be opened</h1>
      <p className="text-[15px] text-ink-2">Check your connection, then try again.</p>
      <button type="button" className={SECONDARY} onClick={reload}>
        Try again
      </button>
    </main>
  );
}

/** Catches a missing Studio script, and nothing else. */
export class StudioFailed extends Component<{ children: ReactNode }, { error: unknown }> {
  override state: { error: unknown } = { error: null };

  static getDerivedStateFromError(error: unknown) {
    return { error };
  }

  override render() {
    const { error } = this.state;
    if (error === null) return this.props.children;
    if (!(error instanceof NoScript)) throw error; // a fault of ours, not of the connection
    return <NoStudio />;
  }
}
