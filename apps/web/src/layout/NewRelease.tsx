// An open page moves to a new release by itself (self-hosting part 6, L7): once a link has been
// followed, the page it leads to is loaded from the server. Never under someone reading or typing,
// nor before what they did is saved, nor twice for one release.
import { type QueryClient, useQueryClient } from "@tanstack/react-query";
import { Component, type ReactNode, useEffect, useRef } from "react";
import { useLocation, useNavigationType } from "react-router";
import { fetchMe } from "../api/accounts";
import { newerRelease } from "../api/release";
import { keptHere } from "../learner/shared";
import { SECONDARY } from "./buttons";
import { reload } from "./leave";

const TRIED = "code-release";
/** After this long on a page, its reader may have begun something there. */
const SOON_MS = 1500;

/** Whether this tab may load itself again for `release`: once, and only if it can remember that. */
function mayTry(release: number): boolean {
  try {
    if (sessionStorage.getItem(TRIED) === String(release)) return false;
    sessionStorage.setItem(TRIED, String(release));
    return true;
  } catch {
    return false;
  }
}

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

export function MoveToNewRelease() {
  const { pathname } = useLocation();
  const how = useNavigationType();
  const client = useQueryClient();
  const at = useRef(pathname);
  useEffect(() => {
    if (pathname === at.current) return;
    at.current = pathname;
    const release = newerRelease();
    // A page that corrects its own address was not left.
    if (release === null || how === "REPLACE") return;
    const arrived = performance.now();
    const left = new AbortController();
    void (async () => {
      await saved(client, left.signal);
      if (!(await keptHere())) return;
      if (left.signal.aborted || performance.now() - arrived > SOON_MS) return;
      if (mayTry(release)) reload();
    })();
    return () => left.abort();
  }, [pathname, how, client]);
  return null;
}

/** Studio's script could not be had. */
class NoScript extends Error {}

/** Studio's script. A new release takes the old one away, so a failure asks the API which release
 * this is; only then is loading the page again any help. */
export async function loadStudio<T>(load: () => Promise<T>): Promise<T> {
  try {
    return await load();
  } catch {
    await fetchMe().catch(() => {});
    const release = newerRelease();
    if (release === null || !mayTry(release)) throw new NoScript();
    reload();
    return new Promise<T>(() => {}); // the page is going
  }
}

/** What shows when Studio's script cannot be had. */
export class StudioFailed extends Component<{ children: ReactNode }, { error: unknown }> {
  override state: { error: unknown } = { error: null };

  static getDerivedStateFromError(error: unknown) {
    return { error };
  }

  override render() {
    const { error } = this.state;
    if (error === null) return this.props.children;
    if (!(error instanceof NoScript)) throw error; // a fault of ours, not of the connection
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
}
