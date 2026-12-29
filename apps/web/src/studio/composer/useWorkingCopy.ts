// The figure's working copy (M6.5 spec, M6CO.2): the file's text, which every edit changes and
// nothing stores until Save. The sheets, the form and Edit as YAML all edit this one text. The
// server checks it (part 8 spec, K5): a dry run of the edit Save would send, half a second after
// typing stops. While a copy is refused, the preview keeps the last drawing that read.
import { useMemo, useRef, useState } from "react";
import type { FigureOut } from "../../api/schema";
import { findingsOf } from "../../figures/types";
import { apply, type Op, openFile } from "../../yaml/document";
import { type Checkable, useDryRun } from "../editing/useDryRun";

export function useWorkingCopy(
  initial: string | null,
  /** Where a copy is checked: the draft, and the edit Save would send for a text. */
  ask: { draftId: string; editOf: (text: string) => Checkable | null },
  /** The figure as it is saved, drawn until the first answer. */
  saved: FigureOut | null = null,
) {
  const [text, setTyped] = useState(initial ?? "");
  const [note, setNote] = useState<string | null>(null);
  const fd = useMemo(() => openFile(text), [text]);
  const change = useMemo(() => (text === "" ? null : ask.editOf(text)), [text, ask.editOf]);
  const run = useDryRun(ask.draftId, change);
  const good = useRef<FigureOut | null>(saved);
  // The figure as far as it reads: drawn whenever its data and task read, though its alt text or
  // source may still refuse the file (M6FA.6): Describe does not change what is drawn or asked.
  const read = run.checked?.figure ?? null;
  // While the next copy is asked, what the last answer drew stays: a task's states do not blink.
  const shown = run.checked !== null ? read : (run.last?.figure ?? null);
  if (read !== null) {
    // While the data reads the same (only the alt text or source changed), the last good data and
    // what was derived from it are kept as they were, so the preview has nothing to redraw (#399).
    const last = good.current;
    const same =
      last !== null &&
      last.component === read.component &&
      JSON.stringify(last.data) === JSON.stringify(read.data) &&
      JSON.stringify(last.interact ?? null) === JSON.stringify(read.interact ?? null);
    const described =
      last !== null &&
      last.alt === read.alt &&
      JSON.stringify(last.source ?? null) === JSON.stringify(read.source ?? null);
    good.current = same
      ? described
        ? last
        : { ...last, alt: read.alt, source: read.source }
      : read;
  }
  const saves = run.checked?.saves === true;
  return {
    text,
    fd,
    /** The figure as the server read it, once it would save; null until then. */
    figure: saves ? read : null,
    /** What the server says is wrong with the copy on screen; none while it is asked. */
    problems: findingsOf(run.checked?.problems ?? []),
    lastGood: good.current,
    /** A figure that asks a question, drawn in every state once its data and task read. */
    asking: shown !== null && shown.interact != null ? shown : null,
    /** Whether Save would store this copy, as the server said of it. */
    saves,
    /** An answer is being waited for. */
    checking: run.pending,
    /** Why the server would not check it: a stale draft, a refused edit. */
    error: run.error,
    changed: text !== (initial ?? ""),
    note,
    setText: (next: string) => {
      setNote(null);
      setTyped(next);
    },
    edit: (ops: Op[], said?: string) => {
      setNote(said ?? null);
      setTyped(apply(fd, ops));
    },
  };
}

export type WorkingCopy = ReturnType<typeof useWorkingCopy>;
