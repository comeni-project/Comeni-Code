// A question as a self-test asks it (M4.8d spec, M4P.7): its place, the stem as the page draws
// blocks, and the kind's control — no hints, no feedback, no rationale. The builder previews it;
// the self-test (M8) asks it.
import { useEffect, useMemo, useState } from "react";
import type { AnswerKind, FigureOut } from "../api/schema";
import type { Block } from "../body/body";
import { FigureAnswer } from "../figures/answer/FigureAnswer";
import { Figure } from "../figures/Figure";
import { Field, TextInput } from "../ui/Field";
import { Body } from "./Body";
import { OrderAnswer, shuffled } from "./OrderAnswer";
import type { Pictures } from "./Picture";

export interface TestAsk {
  stem: Block[];
  kind: AnswerKind;
  options: string[];
  unit: string;
  steps: string[];
  /** A figure question's figure: the one its stem places, drawn as the answer (M6FA.3). */
  figure?: string | null;
  /** Each option's figure, by stem, where the option is one (M6FA.3). */
  optionFigures?: (string | null)[];
}

const LETTERS = "ABCDE";
const FIELD =
  "rounded-control border-[1.5px] border-border-2 bg-surface px-3 py-2 font-mono text-[14px] focus:border-sel focus:outline-none";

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
  onAnswer?: (given: number | string | string[]) => void;
  busy?: boolean;
  /** The figures a stem places, by stem (M6FG.1). */
  figures?: FigureOut[];
  pictures?: Pictures | undefined;
  /** The question and its answers alone, large; the page has the buttons (M8.3 P6). */
  plain?: boolean;
  /** What is answered as it stands, null while nothing is. */
  onGiven?: (given: number | string | string[] | null) => void;
}) {
  const [picked, setPicked] = useState<number | null>(null);
  const [given, setGiven] = useState("");
  const [selection, setSelection] = useState<string[]>([]);
  const [order, setOrder] = useState<string[] | null>(null);
  const record = (stem: string | null | undefined) =>
    stem ? figures.find((f) => f.stem === stem) : undefined;
  const answering = ask.kind === "figure" ? record(ask.figure) : undefined;
  // The stem's figure is the answer, drawn once, below the rest of the stem.
  const stem =
    ask.kind === "figure"
      ? ask.stem.filter((block) => !(block.kind === "figure" && block.file === ask.figure))
      : ask.stem;
  // The steps are dealt by place, so an edited step keeps its place and shows its new words;
  // they are dealt again only when a step is added or removed (#268).
  const count = ask.steps.length;
  // biome-ignore lint/correctness/useExhaustiveDependencies: dealt again only when the count changes
  const places = useMemo(() => shuffle([...Array(count).keys()].map(String)).map(Number), [count]);
  const steps = places.map((at) => ask.steps[at] ?? "");
  const answerOf = (): number | string | string[] | null => {
    if (ask.kind === "choice") return picked;
    if (ask.kind === "order") return order; // null as dealt, which is never right
    if (ask.kind === "figure") return selection.length > 0 ? selection : null;
    if (given.trim() === "") return null;
    // A plain question hands a number over as typed; the page reads it (M8.3).
    if (ask.kind === "number" && !plain) {
      const read = Number(given);
      return Number.isFinite(read) ? read : null;
    }
    return given.trim();
  };
  const ready = answerOf();
  const told = JSON.stringify(ready);
  useEffect(() => onGiven?.(JSON.parse(told)), [told, onGiven]);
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
      {ask.kind === "figure" ? (
        answering === undefined ? (
          <Figure record={undefined} stem={ask.figure ?? ""} caption="" number={null} />
        ) : (
          <FigureAnswer record={answering} selection={selection} onSelect={setSelection} />
        )
      ) : ask.kind === "choice" ? (
        <div className={`grid ${plain ? "gap-2.5" : phone ? "gap-1.5" : "grid-cols-2 gap-1.5"}`}>
          {ask.options.map((text, at) => (
            <button
              // biome-ignore lint/suspicious/noArrayIndexKey: two options may say the same while typed
              key={at}
              type="button"
              // own control: an answer's options
              aria-pressed={picked === at}
              onClick={() => setPicked(at)}
              className={`flex items-center gap-2 border text-left ${
                plain ? "rounded-xl px-5 py-4 text-[16px]" : "rounded-lg px-2.5 py-2 text-[13.5px]"
              } ${picked === at ? "border-sel bg-sel-soft" : "border-border-2 bg-surface"}`}
            >
              {!plain && (
                <>
                  <span className="font-mono text-[11px] text-ink-3">{LETTERS[at]}</span>{" "}
                </>
              )}
              {ask.optionFigures?.[at] ? (
                <span className="min-w-0 flex-1">
                  <Figure
                    record={record(ask.optionFigures[at])}
                    stem={ask.optionFigures[at] ?? ""}
                    caption=""
                    number={null}
                  />
                </span>
              ) : (
                text
              )}
            </button>
          ))}
        </div>
      ) : ask.kind === "order" ? (
        <OrderAnswer
          key={steps.join("\u0000")}
          steps={steps}
          disabled={busy}
          onMove={setOrder}
          {...(onAnswer === undefined ? {} : { onCheck: (order: string[]) => onAnswer(order) })}
        />
      ) : (
        <div className="flex flex-wrap items-center gap-2.5">
          <Field label="Your answer" labelClassName="sr-only" className="contents">
            <TextInput
              value={given}
              inputMode={ask.kind === "number" ? "decimal" : "text"}
              spellCheck={false}
              autoComplete="off"
              onChange={(event) => setGiven(event.target.value)}
              className={`${FIELD} ${ask.kind === "number" ? "w-36" : "min-w-0 flex-1"}`}
            />
          </Field>
          {ask.kind === "number" && ask.unit ? (
            <span className="text-[14px] text-ink-2">{ask.unit}</span>
          ) : null}
        </div>
      )}
      {onAnswer !== undefined && ask.kind !== "order" && (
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
