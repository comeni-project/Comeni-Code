// One question about one topic: the answers, I don't know, and Check (M8.3 P6). It says nothing
// of whether the answer was right; the route gets shorter, or it does not.
import { type MouseEvent, useEffect, useRef, useState } from "react";
import type { ExamPoolOut, StopOut } from "../api/schema";
import { PRIMARY, SECONDARY } from "../layout/buttons";
import type { Entry, Event } from "../learner/log";
import { imageUrl } from "../node/Picture";
import { TestQuestion } from "../node/TestQuestion";
import { type Given, grade, pick, testAsk } from "./grade";
import type { Answer } from "./next";

export function Ask({
  stop,
  pool,
  asked,
  entries,
  onAnswer,
  onNone,
}: {
  stop: StopOut;
  pool: ExamPoolOut;
  /** The questions already asked in this sitting. */
  asked: ReadonlySet<string>;
  entries: readonly Entry[];
  onAnswer: (check: string, answer: Answer, event: Event) => void;
  /** The pool holds no question left to ask: the content changed under the route. */
  onNone: () => void;
}) {
  // Picked once: the log may grow while the question is read.
  const [question] = useState(() =>
    pick(
      pool.questions.filter(({ id }) => !asked.has(id)),
      stop.id,
      entries,
    ),
  );
  const [ask] = useState(() => question && testAsk(question));
  const [given, setGiven] = useState<Given | null>(null);
  const top = useRef<HTMLElement>(null);
  useEffect(() => {
    if (question === null) onNone();
    else top.current?.focus();
  }, [question, onNone]);
  if (question === null || ask === null) return null;

  const { id } = question;
  /** The second click of a double click lands on the next question: it is not an answer to it. */
  const once = (act: () => void) => (event: MouseEvent) => {
    if (event.detail <= 1) act();
  };
  const unsure = () => onAnswer(id, "unsure", { kind: "unsure", check: id });
  const check = () => {
    if (given === null) return;
    const { right, misconception } = grade(question, given, pool.figures);
    const event: Event = { kind: "answer", check: id, right, hints: 0, misconception };
    onAnswer(id, right ? "right" : "wrong", event);
  };
  return (
    <section
      ref={top}
      tabIndex={-1}
      aria-label={stop.title}
      className="flex flex-col gap-7 outline-none"
    >
      <div className="flex flex-col gap-2">
        <span className="text-[14px] text-ink-2">{stop.title}</span>
        <TestQuestion
          plain
          ask={ask}
          figures={pool.figures}
          pictures={{ records: pool.images, url: (file) => imageUrl(stop.id, file) }}
          onGiven={setGiven}
        />
      </div>
      <div className="flex items-center justify-between gap-3">
        <button type="button" onClick={once(unsure)} className={SECONDARY}>
          I don't know
        </button>
        <button type="button" disabled={given === null} onClick={once(check)} className={PRIMARY}>
          Check
        </button>
      </div>
    </section>
  );
}
