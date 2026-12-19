// One question about one topic: the answers, I don't know, and Check (M8.3 P6). It says nothing
// of whether the answer was right; the route gets shorter, or it does not.
import { type FormEvent, type MouseEvent, useEffect, useRef, useState } from "react";
import type { ExamPoolOut, ExamQuestionOut } from "../api/schema";
import { PRIMARY, SECONDARY } from "../layout/buttons";
import type { Event } from "../learner/log";
import { NOT_A_NUMBER, readings } from "../node/grading";
import { imageUrl } from "../node/Picture";
import { TestQuestion } from "../node/TestQuestion";
import { type Answer, type Given, grade, testAsk } from "./grade";

export function Ask({
  node,
  topic,
  action,
  question,
  pool: served,
  onAnswer,
}: {
  node: string;
  /** Named above the question; a self-test names none, as that is a hint (W4.1). */
  topic?: string;
  /** What the button that answers says. */
  action: string;
  question: ExamQuestionOut;
  pool: ExamPoolOut;
  onAnswer: (answer: Answer, event: Event, given: Given | null) => void;
}) {
  // Kept as asked: the pool may change while the question is read.
  const [pool] = useState(served);
  const [ask] = useState(() => testAsk(question));
  const [given, setGiven] = useState<Given | null>(null);
  const [unread, setUnread] = useState(false);
  const top = useRef<HTMLElement>(null);
  useEffect(() => top.current?.focus(), []);

  const { id } = question;
  /** The second click of a double click lands on the next question: it is not an answer to it. */
  const again = (event: MouseEvent) => event.detail > 1;
  const check = (submitted: FormEvent) => {
    submitted.preventDefault();
    if (given === null) return;
    if (question.kind === "number" && readings(String(given)).length === 0) {
      setUnread(true);
      return;
    }
    const { right, misconception } = grade(question, given, pool.figures);
    const event: Event = { kind: "answer", check: id, right, hints: 0, misconception };
    onAnswer(right ? "right" : "wrong", event, given);
  };
  return (
    <section ref={top} tabIndex={-1} aria-label={topic ?? "Question"} className="outline-none">
      <form onSubmit={check} className="flex flex-col gap-7">
        <div className="flex flex-col gap-2">
          {topic && <span className="text-[14px] text-ink-2">{topic}</span>}
          <TestQuestion
            plain
            ask={ask}
            figures={pool.figures}
            pictures={{ records: pool.images, url: (file) => imageUrl(node, file) }}
            onGiven={setGiven}
          />
          {unread && (
            <p role="alert" className="text-[14px] text-open">
              {NOT_A_NUMBER}
            </p>
          )}
        </div>
        <div className="flex items-center justify-between gap-3">
          <button
            type="button"
            onClick={(event) => {
              if (!again(event)) onAnswer("unsure", { kind: "unsure", check: id }, null);
            }}
            className={SECONDARY}
          >
            I don't know
          </button>
          <button
            type="submit"
            disabled={given === null}
            onClick={(event) => {
              if (again(event)) event.preventDefault();
            }}
            className={PRIMARY}
          >
            {action}
          </button>
        </div>
      </form>
    </section>
  );
}
