// A question as a self-test asks it (M4.8d spec, M4P.7): its place, the stem as the page draws
// blocks, and the kind's control — no hints, no feedback, no rationale. The builder previews it;
// the self-test (M8) asks it.
import { useCallback, useEffect, useRef, useState } from "react";
import type { FigureOut } from "../api/schema";
import type { Block } from "../body/body";
import type { Answer } from "../body/grading";
import { type Gave, TestControlOf, testing } from "./answering";
import { Body } from "./Body";
import { shuffled } from "./OrderAnswer";
import type { Pictures } from "./Picture";

/** What a self-test asks: the stem as the page draws it, and the answer it is given to (its key
 * hidden, in review). */
export interface TestAsk {
  stem: Block[];
  answer: Answer;
}

export function TestQuestion({
  ask,
  number,
  of,
  phone = false,
  shuffle = shuffled,
  onAnswer,
  busy = false,
  figures = [],
  pictures,
  plain = false,
  onGiven,
}: {
  ask: TestAsk;
  /** Its place, said above it; a plain question has none. */
  number?: number;
  of?: number;
  phone?: boolean;
  /** How an order's steps are dealt: shuffled, and fixed in tests. */
  shuffle?: (steps: string[]) => string[];
  /** Review asks for an answer (M4.9b spec, M4RS.4); without it, nothing is sent (the builder). */
  onAnswer?: (given: Gave) => void;
  busy?: boolean;
  /** The figures a stem places, by stem (M6FG.1). */
  figures?: FigureOut[];
  pictures?: Pictures | undefined;
  /** The question and its answers alone, large; the page has the buttons (M8.3 P6). */
  plain?: boolean;
  /** What is answered as it stands, null while nothing is. */
  onGiven?: (given: Gave | null) => void;
}) {
  const [ready, setReady] = useState<Gave | null>(null);
  const told = useRef(onGiven);
  told.current = onGiven;
  const last = useRef<string | undefined>(undefined);
  // Told once per change of what is answered, whoever draws it (the answer's own control).
  const report = useCallback((given: Gave | null) => {
    const text = JSON.stringify(given);
    if (text === last.current) return;
    last.current = text;
    setReady(given);
    told.current?.(given);
  }, []);
  // Nothing is answered as it is first drawn, whichever control draws it.
  useEffect(() => report(null), [report]);
  const record = (stem: string | null | undefined) =>
    stem ? figures.find((f) => f.stem === stem) : undefined;
  const entry = testing(ask.answer);
  const stem = entry.stem ? entry.stem(ask.answer, ask.stem) : ask.stem;
  return (
    <section className="flex flex-col gap-2.5 text-ink">
      {!plain && (
        <span className="text-[11px] text-ink-3">
          Question {number} of {of} ·{" "}
          {onAnswer === undefined ? "no hints in a test" : "answer before you see the key"}
        </span>
      )}
      <div
        className={`flex flex-col gap-2 font-semibold ${
          plain
            ? "pb-4 [&_p]:text-[24px] [&_p]:leading-[1.3] [&_p]:tracking-[-0.01em] [&_p]:text-ink sm:[&_p]:text-[28px]"
            : "text-[15px] leading-[1.35]"
        }`}
      >
        <Body blocks={stem} questions={[]} figures={figures} pictures={pictures} />
      </div>
      <TestControlOf
        answer={ask.answer}
        record={record}
        plain={plain}
        phone={phone}
        busy={busy}
        shuffle={shuffle}
        onGiven={report}
        onAnswer={onAnswer}
      />
      {onAnswer !== undefined && !entry.sends && (
        <button
          type="button"
          disabled={busy || ready === null}
          onClick={() => {
            if (ready !== null) onAnswer(ready);
          }}
          className="self-start rounded-control border border-border-2 bg-surface px-3.5 py-2 text-[13px] font-semibold disabled:text-ink-3"
        >
          Answer
        </button>
      )}
    </section>
  );
}
