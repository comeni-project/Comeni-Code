// Why the API refused, read in one place: every error answer is a `Message` (errors.py), the
// sentence and its code, then the problems a save's files would have and the checklist's items
// when there are any (M4K.3).
import { ApiUnreachable, sentenceOf } from "./client";
import type { EvidenceRefusedOut, ItemOut, Message, ProblemOut } from "./schema";

export interface Refusal {
  sentence: string;
  /** The diagnostic code, or none when the API gave no answer of its own. */
  code: string | null;
  problems: ProblemOut[];
  items: ItemOut[];
  /** The batch's entry refused, when an evidence batch was. */
  entry: number | null;
  /** Someone else saved first. */
  stale: boolean;
}

export function refusalOf(error: Error | null): Refusal | null {
  if (error === null) return null;
  const body = (error instanceof ApiUnreachable ? error.body : undefined) as
    | Partial<Message & EvidenceRefusedOut>
    | undefined;
  const code = body?.code ?? null;
  return {
    sentence: sentenceOf(error),
    code,
    problems: body?.problems ?? [],
    items: body?.items ?? [],
    entry: body?.entry ?? null,
    stale: code === "CA0203",
  };
}
