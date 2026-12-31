// What the Settings page's sections share: one look, and one way to make a change.
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { sentenceOf } from "../../api/client";
import { queryKeys } from "../../api/queries";

export const PANEL = "flex flex-col gap-4 rounded-panel border border-border bg-surface px-5 py-4";
export const INPUT =
  "h-9 w-full rounded-control border border-border-2 bg-surface px-2.5 text-[13.5px] outline-none focus:border-sel read-only:bg-bg read-only:text-ink-2";
export const LABEL = "text-[13px] font-medium";
export const LINK = "text-[13px] font-medium underline underline-offset-2";

/** One question at a time: its answer, or undefined and a sentence about why not. */
export function useAsked() {
  const [trouble, setTrouble] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const ask = async <Answer>(question: () => Promise<Answer>): Promise<Answer | undefined> => {
    setTrouble(null);
    setBusy(true);
    try {
      return await question();
    } catch (error) {
      setTrouble(error instanceof Error ? sentenceOf(error) : String(error));
      return undefined;
    } finally {
      setBusy(false);
    }
  };
  return { ask, trouble, busy, clear: () => setTrouble(null) };
}

/** A change whose answer is the whole state kept at `key`. */
export function useChange<State>(key: readonly string[]) {
  const client = useQueryClient();
  const { ask, trouble, busy, clear } = useAsked();
  const run = (change: () => Promise<State>) =>
    ask(async () => {
      const after = await change();
      // A read still on its way is older than this answer, and must not take its place.
      await client.cancelQueries({ queryKey: key, exact: true });
      client.setQueryData(key, after);
      void client.invalidateQueries({ queryKey: queryKeys.notices });
      // What is left to set up is on the settings' own answer.
      if (key !== queryKeys.settings) {
        void client.invalidateQueries({ queryKey: queryKeys.settings, exact: true });
      }
      return after;
    });
  return { run, trouble, busy, clear };
}
