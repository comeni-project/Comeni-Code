// What the Settings page's sections share: one look, and one way to make a change.
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { sentenceOf } from "../../api/client";

export const PANEL = "flex flex-col gap-4 rounded-panel border border-border bg-surface px-5 py-4";
export const INPUT =
  "h-9 w-full rounded-control border border-border-2 bg-surface px-2.5 text-[13.5px] outline-none focus:border-sel read-only:bg-bg read-only:text-ink-2";
export const LABEL = "text-[13px] font-medium";
export const LINK = "text-[13px] font-medium underline underline-offset-2";

/** A change whose answer is the whole state kept at `key`, or a sentence about why not. */
export function useChange<State>(key: readonly string[]) {
  const client = useQueryClient();
  const [trouble, setTrouble] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const run = async (change: () => Promise<State>): Promise<boolean> => {
    setTrouble(null);
    setBusy(true);
    try {
      const after = await change();
      // A read still on its way is older than this answer, and must not take its place.
      await client.cancelQueries({ queryKey: key, exact: true });
      client.setQueryData(key, after);
      return true;
    } catch (error) {
      setTrouble(error instanceof Error ? sentenceOf(error) : String(error));
      return false;
    } finally {
      setBusy(false);
    }
  };
  return { run, trouble, busy };
}
