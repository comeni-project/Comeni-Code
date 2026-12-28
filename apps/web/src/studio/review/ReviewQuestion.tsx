// A question in review (M4R.4, M4.9b spec M4RS.4): asked as a test asks it, the key and rationale
// shown only once answered — and whether you were right, which counts but never blocks.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { answeredInto, queryKeys } from "../../api/queries";
import { putAnswer } from "../../api/review";
import type { ExamQuestion, FigureOut, ReviewQuestionOut } from "../../api/schema";
import type { Block } from "../../body/body";
import { answeredBy, type Given, givenOf, keyOf, optionFigures } from "../../body/grading";
import { testAsk } from "../../exam/grade";
import { Figure } from "../../figures/Figure";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { TestQuestion } from "../../node/TestQuestion";
import { DrawnQuestion } from "../workbench/DrawnQuestion";

/** What the reviewer gave, in words: an option by its letter. */
export const shownGiven = (q: ReviewQuestionOut) => {
  const said = givenOf(q.question.answer, q.given as Given | number);
  return said.mark ?? said.words;
};

/** The key, once answered: an option's letter and what it says, a number with its tolerance. */
export const theKey = (q: ReviewQuestionOut) => {
  const { mark, words, within, figure } = keyOf(q.question.answer);
  const shown = figure ? `the figure ${figure}` : words;
  const said = mark === undefined ? shown : `${mark} · ${shown}`;
  return within === undefined ? said : `${said} (${within})`;
};

/** The question's stem as a test asks it: an exam question's own, a try question's ask. */
export const reviewStem = (q: ReviewQuestionOut): Block[] =>
  "stem" in q.question ? q.question.stem : [{ kind: "text", markdown: `${q.question.ask}\n` }];

/** `kmer-count · length 8–20 · k 3–6`: what a varied question is drawn by (M8.6 spec, V6). */
export const drawnBy = ({ kit, params }: NonNullable<ReviewQuestionOut["variants"]>) =>
  [
    kit,
    ...Object.entries(params).map(
      ([name, value]) => `${name} ${Array.isArray(value) ? value.join("–") : value}`,
    ),
  ].join(" · ");

export function ReviewQuestion({
  draftId,
  revision,
  question,
  figures = [],
  changed = false,
}: {
  draftId: string;
  /** The submitted one, so a draft sent again is drawn again. */
  revision: number;
  question: ReviewQuestionOut;
  /** The figures the question shows: a try question's, or those its stem places (M6FG.5). */
  figures?: FigureOut[];
  /** A changed question's earlier key shows once answered, and only the server has it (#297). */
  changed?: boolean;
}) {
  const client = useQueryClient();
  const answer = useMutation({
    mutationFn: (given: unknown) => putAnswer(draftId, question.id, given),
    onSuccess: (graded) => {
      answeredInto(client, draftId, graded);
      if (changed) void client.invalidateQueries({ queryKey: queryKeys.review(draftId) });
    },
  });
  const ask = testAsk({ ...question.question, stem: reviewStem(question) } as ExamQuestion);
  const hints = "hints" in question.question ? question.question.hints : [];
  return (
    <div className="flex max-w-[620px] flex-col gap-2.5">
      {/* A try question's figure, unnumbered as on the page (M6FG.6); a stem draws its own. */}
      {question.pool === "try" &&
        answeredBy(question.question.answer) === null &&
        figures
          .filter((f) => !optionFigures(question.question.answer).includes(f.stem))
          .map((f) => <Figure key={f.stem} record={f} stem={f.stem} caption="" number={null} />)}
      {question.given === null ? (
        <TestQuestion
          ask={ask}
          number={1}
          of={1}
          onAnswer={(given) => answer.mutate(given)}
          figures={figures}
          busy={answer.isPending}
        />
      ) : (
        <div className="flex flex-col gap-2 text-[14px]">
          <p>{`Your answer: ${shownGiven(question)} · ${question.right ? "right" : "wrong"}`}</p>
          <p className="rounded-[10px] border-2 border-btn bg-line-soft px-3 py-2">
            <span className="text-[12px] text-btn">Right answer · </span>
            {theKey(question)}
          </p>
          {question.question.rationale && (
            <p className="text-[13.5px] text-ink-2">{question.question.rationale}</p>
          )}
          {question.variants && (
            <>
              <p className="font-mono text-[12px] text-ink-3">{drawnBy(question.variants)}</p>
              <DrawnQuestion draftId={draftId} id={question.id} revision={revision} first={1} />
            </>
          )}
        </div>
      )}
      {hints.length > 0 && (
        <div className="flex flex-col gap-1 rounded-[10px] bg-bg px-3 py-2.5 text-[12.5px] text-ink-2">
          <span className="font-semibold text-ink">Hints the learner sees</span>
          {hints.map((hint, at) => (
            <span key={hint}>{`${at + 1} · ${hint}`}</span>
          ))}
        </div>
      )}
      <span className="text-[12px] text-ink-3">
        You answer before the right answer is shown; a wrong answer counts, never blocks.
      </span>
      {answer.error !== null && <ErrorNotice error={answer.error} />}
    </div>
  );
}
