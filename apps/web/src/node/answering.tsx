// The control each kind of answer is given with, one table per way of asking (part 2 of the second
// audit, K4): a self-test's (collected, no feedback) here, a try question's in TryQuestion. Each
// table is keyed by kind, so a kind left out does not compile. Nothing here reads the key: a
// reviewer is asked an answer whose key is hidden.
import { type ReactNode, useEffect, useMemo, useState } from "react";
import type { FigureOut } from "../api/schema";
import type { Block } from "../body/body";
import type { Answer, AnswerOf, Kind } from "../body/grading";
import { FigureAnswer } from "../figures/answer/FigureAnswer";
import { Figure } from "../figures/Figure";
import { Field, TextInput } from "../ui/Field";
import { OrderAnswer } from "./OrderAnswer";

/** What a test is given: an option's place, a number as typed (or read), text, or a list. */
export type Gave = number | string | string[];

export interface TestControl<K extends Kind> {
  answer: AnswerOf<K>;
  /** The figure a stem places, by stem. */
  record: (stem: string | null | undefined) => FigureOut | undefined;
  plain: boolean;
  phone: boolean;
  busy: boolean;
  shuffle: (steps: string[]) => string[];
  /** What is answered as it stands, null while nothing is. */
  onGiven: (given: Gave | null) => void;
  /** Review's answer; an order sends itself when checked (M4RS.4). */
  onAnswer?: ((given: Gave) => void) | undefined;
}

interface Testing<K extends Kind> {
  control: (props: TestControl<K>) => ReactNode;
  /** The stem as the control leaves it: a figure answer draws its figure itself, below. */
  stem?: (answer: AnswerOf<K>, stem: Block[]) => Block[];
  /** Whether it sends itself (an order's Check), so the page needs no Answer button. */
  sends?: boolean;
}

const LETTERS = "ABCDE";
const FIELD =
  "rounded-control border-[1.5px] border-border-2 bg-surface px-3 py-2 font-mono text-[14px] focus:border-sel focus:outline-none";

function Choice({ answer, record, plain, phone, onGiven }: TestControl<"choice">) {
  const [picked, setPicked] = useState<number | null>(null);
  useEffect(() => onGiven(picked), [picked, onGiven]);
  return (
    <div className={`grid ${plain ? "gap-2.5" : phone ? "gap-1.5" : "grid-cols-2 gap-1.5"}`}>
      {answer.options.map((option, at) => (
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
          {option.figure ? (
            <span className="min-w-0 flex-1">
              <Figure
                record={record(option.figure)}
                stem={option.figure}
                caption=""
                number={null}
              />
            </span>
          ) : (
            option.text
          )}
        </button>
      ))}
    </div>
  );
}

function Typed({
  plain,
  onGiven,
  number,
  unit,
}: {
  plain: boolean;
  onGiven: (given: Gave | null) => void;
  number: boolean;
  unit: string;
}) {
  const [given, setGiven] = useState("");
  useEffect(() => {
    if (given.trim() === "") return onGiven(null);
    // A plain question hands a number over as typed; the page reads it (M8.3).
    if (number && !plain) {
      const read = Number(given);
      return onGiven(Number.isFinite(read) ? read : null);
    }
    onGiven(given.trim());
  }, [given, number, plain, onGiven]);
  return (
    <div className="flex flex-wrap items-center gap-2.5">
      <Field label="Your answer" labelClassName="sr-only" className="contents">
        <TextInput
          value={given}
          inputMode={number ? "decimal" : "text"}
          spellCheck={false}
          autoComplete="off"
          onChange={(event) => setGiven(event.target.value)}
          className={`${FIELD} ${number ? "w-36" : "min-w-0 flex-1"}`}
        />
      </Field>
      {number && unit ? <span className="text-[14px] text-ink-2">{unit}</span> : null}
    </div>
  );
}

function Order({ answer, busy, shuffle, onGiven, onAnswer }: TestControl<"order">) {
  // The steps are dealt by place, so an edited step keeps its place and shows its new words;
  // they are dealt again only when a step is added or removed (#268).
  const count = answer.steps.length;
  // biome-ignore lint/correctness/useExhaustiveDependencies: dealt again only when the count changes
  const places = useMemo(() => shuffle([...Array(count).keys()].map(String)).map(Number), [count]);
  const steps = places.map((at) => answer.steps[at] ?? "");
  return (
    <OrderAnswer
      key={steps.join("\u0000")}
      steps={steps}
      disabled={busy}
      onMove={onGiven} // null as dealt, which is never right
      {...(onAnswer === undefined ? {} : { onCheck: (order: string[]) => onAnswer(order) })}
    />
  );
}

function Worked({ answer, record, onGiven }: TestControl<"figure">) {
  const [selection, setSelection] = useState<string[]>([]);
  useEffect(() => onGiven(selection.length > 0 ? selection : null), [selection, onGiven]);
  const answering = record(answer.figure);
  return answering === undefined ? (
    <Figure record={undefined} stem={answer.figure ?? ""} caption="" number={null} />
  ) : (
    <FigureAnswer record={answering} selection={selection} onSelect={setSelection} />
  );
}

export const TESTING: { [K in Kind]: Testing<K> } = {
  choice: { control: Choice },
  number: {
    control: ({ answer, plain, onGiven }) => (
      <Typed plain={plain} onGiven={onGiven} number unit={answer.unit ?? ""} />
    ),
  },
  sequence: {
    control: ({ plain, onGiven }) => (
      <Typed plain={plain} onGiven={onGiven} number={false} unit="" />
    ),
  },
  order: { control: Order, sends: true },
  figure: {
    control: Worked,
    stem: (answer, stem) =>
      stem.filter((block) => !(block.kind === "figure" && block.file === answer.figure)),
  },
};

/** The kind's entry, for an answer of that kind. */
export const testing = <K extends Kind>(answer: AnswerOf<K>): Testing<K> =>
  TESTING[answer.kind] as unknown as Testing<K>;

/** An answer of any kind, its control drawn from the table. */
export function TestControlOf(props: TestControl<Kind> & { answer: Answer }) {
  const Control = testing(props.answer).control as (props: TestControl<Kind>) => ReactNode;
  return <Control {...props} />;
}
