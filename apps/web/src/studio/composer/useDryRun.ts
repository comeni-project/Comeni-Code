// What the server says of a working copy (part 8 spec, K5): the edit it would save, sent as a dry
// run once typing has paused for half a second, as Wagtail's live preview does. One request is in
// flight at a time; a newer copy waits for it, then goes alone; an answer for an older copy than
// the one on screen is dropped. Nothing is stored.
import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { queryKeys } from "../../api/queries";
import type { CheckedOut, DraftOut, FigureAssociationIn } from "../../api/schema";
import { type Command, checkEdit } from "../workbench/edits";

export const PAUSE = 500;

export type Checkable = { edit: Command; proposal?: FigureAssociationIn };

export function useDryRun(draftId: string, change: Checkable | null) {
  const client = useQueryClient();
  const key = change === null ? null : JSON.stringify(change);
  const [answer, setAnswer] = useState<{ key: string; checked: CheckedOut } | null>(null);
  const [error, setError] = useState<unknown>(null);
  const latest = useRef(key);
  latest.current = key;
  const flying = useRef(false);
  const queued = useRef<Checkable | null>(null);

  const send = (sent: Checkable) => {
    const draft = client.getQueryData<DraftOut>(queryKeys.draft(draftId));
    if (draft === undefined) return;
    const sentKey = JSON.stringify(sent);
    flying.current = true;
    checkEdit(draftId, draft.revision, sent)
      .then((checked) => {
        if (sentKey !== latest.current) return;
        setAnswer({ key: sentKey, checked });
        setError(null);
      })
      .catch((failed: unknown) => {
        if (sentKey === latest.current) setError(failed);
      })
      .finally(() => {
        flying.current = false;
        const next = queued.current;
        queued.current = null;
        if (next !== null && JSON.stringify(next) === latest.current) send(next);
      });
  };
  const sendRef = useRef(send);
  sendRef.current = send;

  // biome-ignore lint/correctness/useExhaustiveDependencies: the copy's key says when to ask
  useEffect(() => {
    if (change === null) return;
    const timer = setTimeout(() => {
      if (flying.current) queued.current = change;
      else sendRef.current(change);
    }, PAUSE);
    return () => clearTimeout(timer);
  }, [key]);

  const current = answer !== null && answer.key === key ? answer.checked : null;
  return {
    /** The answer for the copy on screen, or null while it is asked. */
    checked: current,
    /** The latest answer, for any copy: what stays drawn while a newer one is asked. */
    last: answer?.checked ?? null,
    pending: change !== null && current === null && error === null,
    error,
  };
}
