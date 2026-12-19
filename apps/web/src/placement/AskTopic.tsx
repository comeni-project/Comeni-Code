// A topic's next question in placement: the one this learner has answered least, not yet asked in
// this sitting (M8.3 P1).
import { useEffect, useState } from "react";
import type { ExamPoolOut, StopOut } from "../api/schema";
import { Ask } from "../exam/Ask";
import { type Answer, pick } from "../exam/grade";
import type { Entry, Event } from "../learner/log";

export function AskTopic({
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
  useEffect(() => {
    if (question === null) onNone();
  }, [question, onNone]);
  if (question === null) return null;
  return (
    <Ask
      node={stop.id}
      topic={stop.title}
      action="Check"
      question={question}
      pool={pool}
      onAnswer={(answer, event) => onAnswer(question.id, answer, event)}
    />
  );
}
