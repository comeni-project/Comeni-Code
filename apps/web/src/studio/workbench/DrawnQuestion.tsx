// A saved question that varies, as the server draws it (M8.6 spec, V6), with its answer, and
// another at the next seed. The exam builder's preview and Review both show it.
import { useState } from "react";
import { useDrawnQuestion } from "../../api/queries";
import type { ExamQuestion } from "../../api/schema";
import { rightAnswer } from "../../body/grading";
import { testAsk } from "../../exam/grade";
import { SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { TestQuestion } from "../../node/TestQuestion";

const LETTERS = "ABCDE";
const answerOf = ({ answer }: ExamQuestion) =>
  answer.kind === "choice"
    ? LETTERS[answer.options.findIndex((option) => option.right)]
    : answer.kind === "varied"
      ? ""
      : rightAnswer(answer);

export function DrawnQuestion({
  draftId,
  id,
  revision,
  first = 0,
  number = 1,
  of = 1,
  phone = false,
}: {
  draftId: string;
  id: string;
  /** The draft's: a save draws afresh. */
  revision: number;
  /** The seed to start at; Review has asked the first drawing already. */
  first?: number;
  number?: number;
  of?: number;
  phone?: boolean;
}) {
  const [seed, setSeed] = useState(first);
  const drawn = useDrawnQuestion(draftId, id, revision, seed);
  const question = drawn.data?.questions[0];
  return (
    <div className="flex flex-col gap-3">
      {drawn.isError && <ErrorNotice error={drawn.error} />}
      {question && (
        <>
          <TestQuestion
            key={`${id}:${revision}:${seed}:${phone}`}
            ask={testAsk(question)}
            number={number}
            of={of}
            phone={phone}
            figures={drawn.data?.figures ?? []}
          />
          <p className="text-[13px] text-ink-2">{`Answer: ${answerOf(question)}`}</p>
        </>
      )}
      <button type="button" onClick={() => setSeed(seed + 1)} className={`${SECONDARY} self-start`}>
        Show another
      </button>
    </div>
  );
}
