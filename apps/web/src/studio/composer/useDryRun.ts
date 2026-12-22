// What the server says of a working copy (part 8 spec, K5): the edit it would save, sent as a dry
// run once typing has paused for half a second, as Wagtail's live preview does. One request is in
// flight at a time; a newer copy waits for it, then goes alone; an answer for an older copy than
// the one on screen is dropped. Nothing is stored.
import { skipToken, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { queryKeys } from "../../api/queries";
import type { CheckedOut, DraftOut, FigureAssociationIn } from "../../api/schema";
import { type Command, checkEdit } from "../workbench/edits";

export const PAUSE = 500;

export type Checkable = { edit: Command; proposal?: FigureAssociationIn };

export function useDryRun(draftId: string, change: Checkable | null) {
  const client = useQueryClient();
  // The draft as the cache holds it, never fetched here: when it moves on (a save, a Reload),
  // the copy is asked again against its new revision.
  const draft = useQuery<DraftOut>({ queryKey: queryKeys.draft(draftId), queryFn: skipToken });
  const revision = draft.data?.revision ?? null;
  const key = change === null ? null : JSON.stringify([revision, change]);
  const [answer, setAnswer] = useState<{ key: string; checked: CheckedOut } | null>(null);
  // A refusal belongs to the copy it was for; a new copy is asked afresh.
  const [failure, setFailure] = useState<{ key: string; error: unknown } | null>(null);
  const latest = useRef(key);
  latest.current = key;
  const flying = useRef(false);
  const queued = useRef<Checkable | null>(null);

  const send = (sent: Checkable) => {
    const held = client.getQueryData<DraftOut>(queryKeys.draft(draftId));
    if (held === undefined) return;
    const sentKey = JSON.stringify([held.revision, sent]);
    flying.current = true;
    checkEdit(draftId, held.revision, sent)
      .then((checked) => {
        if (sentKey === latest.current) setAnswer({ key: sentKey, checked });
      })
      .catch((failed: unknown) => {
        if (sentKey === latest.current) setFailure({ key: sentKey, error: failed });
      })
      .finally(() => {
        flying.current = false;
        const next = queued.current;
        queued.current = null;
        if (next !== null) sendRef.current(next);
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
  const error = failure !== null && failure.key === key ? failure.error : null;
  return {
    /** The answer for the copy on screen, or null while it is asked. */
    checked: current,
    /** The latest answer, for any copy: what stays drawn while a newer one is asked. */
    last: answer?.checked ?? null,
    pending: change !== null && current === null && error === null,
    error,
  };
}
