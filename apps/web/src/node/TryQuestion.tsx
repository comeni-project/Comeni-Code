// A try question in the body, as the L5 board draws it (M3P5.5, tutor spec T6.2).
//
// It is formative: the answer came with the page (M3P1.4) and is checked here. Nothing is stored,
// so the board's "Answered · back in review in 3 days" waits for learner records (T7).
import { useEffect, useId, useRef, useState } from "react";
import type { FigureOut, QuestionOut } from "../api/schema";
import { FigureAnswer } from "../figures/answer/FigureAnswer";
import { Figure } from "../figures/Figure";
import type { Event } from "../learner/log";
import { accepted, type Given, isRight, NOT_A_NUMBER, pairsInOrder, readings } from "./grading";
import { OrderAnswer, shuffled } from "./OrderAnswer";
import { SequenceAnswer } from "./SequenceAnswer";

const KINDS: Record<string, string> = {
  number: "a count",
  choice: "a choice",
  sequence: "a typed answer",
  order: "an order",
  // A figure question says its task: what the learner does (#414).
  trace: "a trace",
  pick: "a pick",
};

const Chevron = ({ up = false }: { up?: boolean }) => (
  <svg
    width="10"
    height="6"
    viewBox="0 0 10 6"
    aria-hidden="true"
    className={up ? "rotate-180" : ""}
  >
    <path d="M1 1l4 4 4-4" className="fill-none stroke-current" strokeWidth={1.6} />
  </svg>
);

/** How many wrong answers before the rationale shows anyway. */
const TRIES = 2;

const path = (selection: string[]) => selection.join(" → ");

function answerOf(question: QuestionOut, figure: FigureOut | undefined): string {
  if (question.kind === "figure") return accepted(figure).map(path).join(" or ");
  if (question.kind === "choice") {
    const right = question.options?.find((option) => option.right);
    return right?.figure ? "the figure marked right" : (right?.text ?? "");
  }
  if (question.kind === "sequence") return String(question.answer ?? "");
  if (question.kind === "order") return (question.steps ?? []).join(" → ");
  return [question.answer, question.unit].filter((part) => part !== null).join(" ");
}

export function TryQuestion({
  question,
  number,
  big = false,
  shuffle = shuffled,
  figure,
  figures = [],
  onEvent,
}: {
  question: QuestionOut;
  number: number;
  big?: boolean;
  /** The figure the question shows, drawn under its ask (M6FG.1); unnumbered. */
  figure?: FigureOut | undefined;
  /** The node's figures, by stem: a figure question's, and its options' (M6FA.3, M6FA.4). */
  figures?: FigureOut[];
  /** How an order's steps are dealt: shuffled, and fixed in tests. */
  shuffle?: (steps: string[]) => string[];
  /** What the learner did, for the evidence log (M8.2 D1); a learner's page passes it. */
  onEvent?: ((event: Event) => void) | undefined;
}) {
  // First steps asks one question at a time, in the open (T10.2): there is nothing to unfold.
  const [open, setOpen] = useState(big);
  const [given, setGiven] = useState("");
  const [picked, setPicked] = useState<string | null>(null);
  const [wrong, setWrong] = useState(0);
  const [right, setRight] = useState(false);
  const [shown, setShown] = useState(false);
  const [hints, setHints] = useState(0);
  const [unread, setUnread] = useState(false);
  const field = useId();
  const [orderSteps] = useState(() => shuffle(question.steps ?? []));
  const [lastOrder, setLastOrder] = useState<string[] | null>(null);
  const [selection, setSelection] = useState<string[]>([]);
  const [checkedWrong, setCheckedWrong] = useState(false);
  const drawn = (stem: string | null | undefined) =>
    stem
      ? (figures.find((f) => f.stem === stem) ?? (stem === question.figure ? figure : undefined))
      : undefined;
  const asked = drawn(question.figure) ?? figure;

  const answer = answerOf(question, asked);
  const done = right || shown || wrong >= TRIES;

  function check(value: Given) {
    if (right) return;
    const isRightNow = isRight(question, value, asked);
    onEvent?.({ kind: "answer", check: question.id, right: isRightNow, hints });
    if (isRightNow) setRight(true);
    else {
      setWrong(wrong + 1);
      setCheckedWrong(true);
      // The last try shows the answer: a reveal, not a pass.
      if (wrong + 1 >= TRIES) onEvent?.({ kind: "shown", check: question.id });
    }
  }

  const told = question.kind === "figure" ? String(asked?.interact?.task ?? "") : question.kind;
  const meta = `1 min · ${KINDS[told] ?? "a question"}`;
  // A right figure answer takes its buttons away; focus goes to what was found, not to the page.
  const feedback = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    if (right && question.kind === "figure") feedback.current?.focus();
  }, [right, question.kind]);
  const badge = (
    <span className="flex size-[26px] shrink-0 items-center justify-center rounded-lg border-[1.5px] border-sel font-mono text-[12px] text-sel">
      {number}
    </span>
  );

  if (!open) {
    return (
      <section className="my-1 rounded-xl border border-border-2 bg-surface">
        <button
          type="button"
          aria-expanded={false}
          onClick={() => setOpen(true)}
          className="flex w-full items-center gap-3.5 rounded-xl px-4 py-3 text-left hover:border-sel"
        >
          {badge}
          <span className="flex min-w-0 flex-1 flex-col gap-0.5">
            <span className="text-[14.5px] font-medium">{question.ask}</span>
            <span className="text-[12px] text-ink-3">{meta}</span>
          </span>
          <span className="flex shrink-0 items-center gap-1.5 text-[13px] font-semibold text-sel">
            Try it <Chevron />
          </span>
        </button>
      </section>
    );
  }

  return (
    <section
      className={`flex flex-col border-2 border-sel bg-surface ${
        big
          ? "my-2 gap-3.5 rounded-[18px] px-7 py-[26px]"
          : "my-1 gap-3.5 rounded-[14px] px-5 py-[18px]"
      }`}
    >
      {big ? (
        <>
          <span className="text-[15px] font-semibold text-sel">Try it · question {number}</span>
          <span className="text-[24px] leading-[1.35] font-semibold">{question.ask}</span>
        </>
      ) : (
        <div className="flex items-center gap-3">
          {badge}
          <span className="min-w-0 flex-1 text-[16px] font-semibold">{question.ask}</span>
          <span className="shrink-0 text-[12px] text-ink-3">{meta}</span>
          <button
            type="button"
            aria-expanded={true}
            aria-label="Try it"
            onClick={() => setOpen(false)}
            className="shrink-0 p-1 text-sel"
          >
            <Chevron up />
          </button>
        </div>
      )}

      {question.figure && question.kind !== "figure" && (
        <Figure record={asked} stem={question.figure} caption="" number={null} />
      )}

      {question.kind === "figure" ? (
        asked === undefined ? (
          <Figure record={undefined} stem={question.figure ?? ""} caption="" number={null} />
        ) : (
          <FigureAnswer
            record={asked}
            selection={selection}
            onSelect={(next) => {
              setSelection(next);
              setCheckedWrong(false);
            }}
            outcome={right ? "right" : done ? "revealed" : checkedWrong ? "wrong" : null}
            onCheck={() => check(selection)}
            again={wrong > 0}
          />
        )
      ) : question.kind === "choice" ? (
        <div
          className={
            big
              ? "grid gap-3 sm:grid-cols-2"
              : "grid gap-2.5 sm:grid-cols-[repeat(auto-fit,minmax(9rem,1fr))]"
          }
        >
          {(question.options ?? []).map((option) => {
            // An option is its text, or a figure drawn and named by its alt text (M6FA.3).
            const said = option.figure || option.text;
            const chosen = picked === said;
            const tone =
              chosen && option.right
                ? `${big ? "border-[2.5px]" : "border-2"} border-btn bg-line-soft`
                : chosen
                  ? `${big ? "border-[2.5px]" : "border-2"} border-open bg-open-soft`
                  : `${big ? "border-[1.5px]" : "border"} border-border-2 bg-surface hover:border-sel ${big ? "" : "text-ink-3 hover:text-ink"}`;
            return (
              <button
                key={said}
                type="button"
                aria-pressed={chosen}
                disabled={right}
                onClick={() => {
                  setPicked(said);
                  check(said);
                }}
                className={`flex items-center gap-3.5 text-left ${
                  big
                    ? "rounded-[14px] px-5 py-[18px] text-[19px]"
                    : "gap-2.5 rounded-[10px] px-3.5 py-2.5 font-mono text-[14.5px]"
                } ${tone}`}
              >
                {chosen && option.right ? (
                  <svg
                    width={big ? 20 : 14}
                    height={big ? 20 : 14}
                    viewBox="0 0 14 14"
                    aria-hidden="true"
                  >
                    <path
                      d="M2.5 7.5l3 3 6-7"
                      className="fill-none stroke-btn"
                      strokeWidth={2}
                      strokeLinecap="round"
                    />
                  </svg>
                ) : big ? (
                  // The board gives a First steps answer an empty circle to aim at.
                  <span
                    aria-hidden="true"
                    className={`size-5 shrink-0 rounded-full border-2 ${chosen ? "border-open" : "border-border-2"}`}
                  />
                ) : null}
                {option.figure ? (
                  <span className="min-w-0 flex-1">
                    <Figure
                      record={drawn(option.figure)}
                      stem={option.figure}
                      caption=""
                      number={null}
                    />
                  </span>
                ) : (
                  option.text
                )}
              </button>
            );
          })}
        </div>
      ) : question.kind === "sequence" ? (
        <SequenceAnswer disabled={right} onCheck={check} />
      ) : question.kind === "order" ? (
        <OrderAnswer
          steps={orderSteps}
          disabled={right}
          onCheck={(order) => {
            setLastOrder(order);
            check(order);
          }}
        />
      ) : (
        <form
          className="flex flex-wrap items-center gap-2.5"
          onSubmit={(event) => {
            event.preventDefault();
            // Not a number is not a wrong answer: it takes no try and is not recorded.
            const read = readings(given).length > 0;
            setUnread(!read);
            if (read) check(given);
          }}
        >
          <label htmlFor={field} className="sr-only">
            Your answer
          </label>
          <input
            id={field}
            inputMode="decimal"
            spellCheck={false}
            autoComplete="off"
            value={given}
            disabled={right}
            onChange={(event) => setGiven(event.target.value)}
            className="w-36 rounded-control border-[1.5px] border-border-2 bg-surface px-3 py-2 font-mono text-[14px] focus:border-sel focus:outline-none"
          />
          {question.unit ? <span className="text-[14px] text-ink-2">{question.unit}</span> : null}
          <button
            type="submit"
            disabled={right}
            className="rounded-control bg-btn px-4 py-2 text-[13.5px] font-semibold text-btn-ink shadow-[0_3px_0_0_var(--btn-sh)] hover:brightness-110 disabled:opacity-60"
          >
            Check
          </button>
          {unread && (
            <p role="alert" className="basis-full text-[13.5px] text-open">
              {NOT_A_NUMBER}
            </p>
          )}
        </form>
      )}

      {wrong > 0 && !right ? (
        <p className="text-[13.5px] text-open">
          <b className="font-semibold">
            {question.kind === "order" && lastOrder !== null
              ? `${pairsInOrder(question, lastOrder).join(" of ")} pairs in order.`
              : "Not quite."}
          </b>
          {done ? "" : " Try again, or take a hint."}
        </p>
      ) : null}

      {hints > 0 || !done ? (
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-2 text-[12.5px] text-ink-2">
          {hints < question.hints.length && !done ? (
            <button
              type="button"
              onClick={() => setHints(hints + 1)}
              className={`rounded-lg border border-border-2 bg-surface font-medium text-ink hover:border-sel ${
                big
                  ? "rounded-xl border-[1.5px] px-[18px] py-3 text-[16px] text-ink-2"
                  : "px-2.5 py-1"
              }`}
            >
              Show a hint
            </button>
          ) : null}
          {hints > 0 ? (
            <span className="rounded-lg border border-border-2 bg-surface px-2.5 py-1">
              Hint {hints} of {question.hints.length} used
            </span>
          ) : null}
          {!done ? (
            <button
              type="button"
              onClick={() => {
                setShown(true);
                onEvent?.({ kind: "shown", check: question.id });
              }}
              className="px-1 py-1 text-ink-3 underline hover:text-ink"
            >
              Show the answer
            </button>
          ) : null}
          {hints > 0 ? (
            <ol className="flex w-full flex-col gap-1 text-ink-3">
              {question.hints.slice(0, hints).map((hint) => (
                <li key={hint}>
                  “<span>{hint}</span>”
                </li>
              ))}
            </ol>
          ) : null}
        </div>
      ) : null}

      {done ? (
        <div
          className={`flex flex-col gap-1 bg-line-soft ${
            big ? "rounded-[14px] px-[18px] py-4" : "rounded-[10px] px-3.5 py-3"
          }`}
        >
          <p
            ref={feedback}
            tabIndex={-1}
            className={`outline-none ${big ? "text-[19px] font-semibold" : "text-[14px] font-semibold"}`}
          >
            <span className="text-btn">
              {right
                ? `Right — ${question.kind === "figure" ? path(selection) : answer}.`
                : `The answer is ${answer}.`}
            </span>{" "}
            <span className="font-medium text-ink-2">Why:</span>
          </p>
          <p className={`leading-[1.55] text-ink ${big ? "text-[17px]" : "text-[13.5px]"}`}>
            {question.rationale}
          </p>
        </div>
      ) : null}
    </section>
  );
}
