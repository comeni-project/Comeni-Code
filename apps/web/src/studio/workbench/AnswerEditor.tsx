// A question's answer, for both pools (M4.8d spec, M4P.6): the kind switch and each kind's editor —
// a choice's options, a number with its unit and tolerance, a sequence with what else is accepted,
// an order's steps in their right order. In the exam pool a wrong option names a misconception or
// says it is plain on purpose; a try option has neither (#257).

import { type ReactNode, useId, useRef, useState } from "react";
import { FormField } from "../../account/FormField";
import type { FigureOut, Option } from "../../api/schema";
import { LIMITS } from "../../api/vocabulary";
import { type Answer, type AnswerOf, accepted, type Kind } from "../../body/grading";
import { Field, Select, TextArea, TextInput } from "../../ui/Field";
import { Segmented } from "../../ui/Segmented";
import { BOX, LABEL } from "../editing/bench";
import { blankOptions } from "./question";

/** The node's figures as a question may use them (M6FA.7): those with a task answer a figure
 * question, those without may be options. Each pool says how a chosen figure is written. */
export interface FigureChoices {
  tasked: FigureOut[];
  plain: string[];
  chosen: string | null;
  onChoose: (stem: string) => void;
  /** Make a figure for this question in the composer, at Choose; absent until it is saved. */
  onNew?: () => void;
  /** Open the chosen figure in the composer. */
  onOpen?: (stem: string) => void;
}

const LETTERS = "ABCDE";
const SMALL = "rounded-[6px] px-1.5 py-0.5 text-[12px] text-ink-2 hover:bg-bg disabled:opacity-40";

/** An exam's choice starts with three options, the first right (CS0818). */
export const blankExamOptions = (): Option[] =>
  [0, 1, 2].map((at) => ({ text: "", right: at === 0, misconception: "", plain: false }));

interface Fields<K extends Kind> {
  value: AnswerOf<K>;
  onChange: (value: Answer) => void;
  exam: boolean;
  figures: FigureChoices | undefined;
}

/** Each kind: what the switch calls it, how a question of it starts, and the fields it is edited
 * by, so a kind left out does not compile. A number starts with no value, which the API refuses
 * until one is typed. */
const KINDS: {
  [K in Kind]: {
    label: string;
    blank: (exam: boolean) => AnswerOf<K>;
    fields: (props: Fields<K>) => ReactNode;
  };
} = {
  choice: {
    label: "Choice",
    blank: (exam) => ({ kind: "choice", options: exam ? blankExamOptions() : blankOptions() }),
    fields: ({ value, onChange, exam, figures }) => (
      <Options
        options={value.options}
        exam={exam}
        figures={figures?.plain ?? []}
        onChange={(options) => onChange({ ...value, options })}
      />
    ),
  },
  number: {
    label: "Number",
    blank: () => ({ kind: "number", value: Number.NaN }),
    fields: ({ value, onChange }) => (
      <div className="grid gap-2.5 sm:grid-cols-3">
        <NumberField
          label="Answer"
          value={Number.isNaN(value.value) ? null : value.value}
          onChange={(read) => onChange({ ...value, value: read ?? Number.NaN })}
        />
        <FormField
          label="Unit"
          value={value.unit ?? ""}
          onChange={(unit) => onChange({ ...value, unit })}
        />
        <NumberField
          label="Tolerance"
          value={value.tolerance ?? null}
          onChange={(tolerance) => onChange({ ...value, tolerance })}
        />
      </div>
    ),
  },
  sequence: {
    label: "Sequence",
    blank: () => ({ kind: "sequence", value: "" }),
    fields: ({ value, onChange }) => <SequenceFields value={value} onChange={onChange} />,
  },
  order: {
    label: "Order",
    blank: () => ({ kind: "order", steps: ["", "", ""] }),
    fields: ({ value, onChange }) => (
      <Steps steps={value.steps} onChange={(steps) => onChange({ ...value, steps })} />
    ),
  },
  figure: {
    label: "Figure",
    blank: () => ({ kind: "figure", figure: "" }),
    fields: ({ figures }) => (figures === undefined ? null : <FigureKind figures={figures} />),
  },
};

/** A new answer of `kind`: nothing of the other kind is kept (CS0337). */
export const blankAnswer = (kind: Kind, exam: boolean): Answer => KINDS[kind].blank(exam);

export function AnswerEditor({
  value,
  onChange,
  exam = false,
  kinds = true,
  figures,
}: {
  value: Answer;
  onChange: (value: Answer) => void;
  exam?: boolean;
  /** false: the kind switch is drawn elsewhere, as the exam pool's Answer header does. */
  kinds?: boolean;
  figures?: FigureChoices;
}) {
  return (
    <>
      {kinds && <KindSwitch value={value} onChange={onChange} exam={exam} />}
      <KindFields value={value} onChange={onChange} exam={exam} figures={figures} />
    </>
  );
}

/** The kind's own fields, from the table. */
function KindFields(props: Fields<Kind> & { value: Answer }) {
  // Drawn as a component, so an entry may hold state of its own.
  const Own = KINDS[props.value.kind].fields as (props: Fields<Kind>) => ReactNode;
  return <Own {...props} />;
}

/** Choice, Number, Sequence, Order or Figure; changing it starts the answer anew (CS0337). */
export function KindSwitch({
  value,
  onChange,
  exam = false,
}: {
  value: Answer;
  onChange: (value: Answer) => void;
  exam?: boolean;
}) {
  return (
    <Segmented
      label="Answer kind"
      value={value.kind}
      onChange={(kind) => onChange(blankAnswer(kind, exam))}
      options={(Object.keys(KINDS) as Kind[]).map((kind) => ({
        key: kind,
        label: KINDS[kind].label,
      }))}
    />
  );
}

/** A figure question's answer: the figure with a task it is answered by, and what that figure
 * computes as right, named (M6FA.7). */
function FigureKind({ figures }: { figures: FigureChoices }) {
  const chosen = figures.tasked.find((f) => f.stem === figures.chosen);
  const right = accepted(chosen).map((selection) => selection.join(" → "));
  return (
    <div className="flex flex-col gap-2">
      <Field label="Answered by" labelClassName={LABEL} className="contents">
        <Select
          value={figures.chosen ?? ""}
          onChange={(e) => figures.onChoose(e.target.value)}
          className={`${BOX} h-10 font-mono text-[13px]`}
        >
          <option value="">Choose a figure with a task</option>
          {figures.tasked.map((f) => (
            <option key={f.stem} value={f.stem}>
              {f.stem}
            </option>
          ))}
        </Select>
      </Field>
      {chosen !== undefined && (
        <p data-testid="figure-answer-computed" className="font-mono text-[12.5px] text-ink-2">
          {`right: ${right.join(" or ")}`}
        </p>
      )}
      <div className="flex gap-3 text-[12.5px] font-medium">
        {figures.onNew && (
          <button type="button" className="text-sel hover:text-ink" onClick={figures.onNew}>
            New figure
          </button>
        )}
        {chosen !== undefined && figures.onOpen && (
          <button
            type="button"
            className="text-sel hover:text-ink"
            onClick={() => figures.onOpen?.(chosen.stem)}
          >
            Open in the composer
          </button>
        )}
      </div>
      <span className="text-[12.5px] text-ink-3">
        A figure answer is computed by its component, never typed; its task is set in the composer’s
        Interaction step.
      </span>
    </div>
  );
}

function Options({
  options,
  exam,
  figures,
  onChange,
}: {
  options: Option[];
  exam: boolean;
  /** The node's figures without a task, any of which an option may be (M6FA.3). */
  figures: string[];
  onChange: (options: Option[]) => void;
}) {
  const group = useId();
  // Focus stays in the editor when an option goes, so leaving the block afterwards still saves it.
  const add = useRef<HTMLButtonElement>(null);
  const set = (at: number, option: Option) =>
    onChange(options.map((o, i) => (i === at ? option : o)));
  const fewest = exam ? 3 : 2;
  return (
    <div className="flex flex-col gap-2">
      {options.map((option, at) => {
        const letter = LETTERS[at] ?? String(at + 1);
        const row = `flex flex-col gap-1.5 rounded-[10px] p-2.5 ${
          option.right ? "border-2 border-btn bg-line-soft" : "border border-border bg-surface"
        }`;
        return (
          // biome-ignore lint/suspicious/noArrayIndexKey: an option has no identity beyond its place
          <div key={at} className={row}>
            <div className="flex items-center gap-2.5">
              <label
                className={`flex size-6 shrink-0 cursor-pointer items-center justify-center rounded-[7px] font-mono text-[12px] font-semibold has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-sel ${
                  option.right ? "bg-btn text-btn-ink" : "border-[1.5px] border-border-2 text-ink-2"
                }`}
              >
                {letter}
                <input
                  // own control: which option is right
                  type="radio"
                  className="sr-only"
                  name={group}
                  aria-label={`Option ${letter} is the right answer`}
                  checked={option.right === true}
                  onChange={() =>
                    onChange(
                      options.map((o, i) =>
                        i === at
                          ? {
                              ...o,
                              right: true,
                              misconception: "",
                              ...(exam ? { plain: false } : {}),
                            }
                          : { ...o, right: false },
                      ),
                    )
                  }
                />
              </label>
              {option.figure ? (
                <span className="flex-1 font-mono text-[13px]">{option.figure}</span>
              ) : (
                <input
                  aria-label={`Option ${letter}`}
                  value={option.text ?? ""}
                  onChange={(e) => set(at, { ...option, text: e.target.value })}
                  className={`${BOX} h-9 flex-1`}
                />
              )}
              {figures.length > 0 && (
                <select
                  aria-label={`Option ${letter} is`}
                  value={option.figure ?? ""}
                  onChange={(e) => {
                    const { figure: _was, ...rest } = option;
                    set(
                      at,
                      e.target.value === "" ? rest : { ...rest, text: "", figure: e.target.value },
                    );
                  }}
                  className={`${BOX} h-9 w-36 font-mono text-[12px]`}
                >
                  <option value="">text</option>
                  {figures.map((stem) => (
                    <option key={stem} value={stem}>
                      {stem}
                    </option>
                  ))}
                </select>
              )}
              <button
                type="button"
                aria-label={`Remove option ${letter}`}
                disabled={options.length <= fewest}
                onClick={() => {
                  add.current?.focus();
                  onChange(options.filter((_, i) => i !== at));
                }}
                className={SMALL}
              >
                Remove
              </button>
            </div>
            {option.right && <span className="pl-[34px] text-[12px] text-btn">Correct answer</span>}
            {exam && !option.right && (
              <div className="flex flex-wrap items-center gap-2 pl-[34px]">
                <span className="text-[12px] text-ink-2">Misconception:</span>
                <input
                  aria-label={`Misconception of option ${letter}`}
                  placeholder="the misconception this answer reveals"
                  value={option.misconception ?? ""}
                  onChange={(e) =>
                    set(at, { ...option, misconception: e.target.value, plain: false })
                  }
                  className={`${BOX} h-8 min-w-0 flex-1 text-[13px]`}
                />
                <label className="flex items-center gap-1.5 text-[12.5px] text-ink-2">
                  <input
                    type="checkbox"
                    aria-label={`Option ${letter} is plain on purpose`}
                    checked={option.plain === true}
                    onChange={(e) =>
                      set(at, { ...option, plain: e.target.checked, misconception: "" })
                    }
                  />
                  Plain on purpose
                </label>
              </div>
            )}
          </div>
        );
      })}
      <div className="flex items-center justify-between gap-3 text-[12px] text-ink-2">
        {exam ? <span>Options are shuffled per learner.</span> : <span />}
        <button
          ref={add}
          type="button"
          disabled={options.length >= LETTERS.length}
          onClick={() =>
            onChange([
              ...options,
              { text: "", right: false, misconception: "", ...(exam ? { plain: false } : {}) },
            ])
          }
          className="text-[13px] font-medium text-sel disabled:opacity-40"
        >
          + Option
        </button>
      </div>
    </div>
  );
}

function SequenceFields({
  value,
  onChange,
}: {
  value: AnswerOf<"sequence">;
  onChange: (value: Answer) => void;
}) {
  return (
    <div className="flex flex-col gap-2.5">
      <Field label="Answer" className={LABEL}>
        <TextInput
          value={value.value}
          spellCheck={false}
          autoComplete="off"
          onChange={(e) => onChange({ ...value, value: e.target.value })}
          className={`${BOX} h-10 font-mono`}
        />
      </Field>
      <Field
        label="Also accepted"
        className={LABEL}
        hint="One per line."
        hintClassName="text-[12.5px] font-normal text-ink-3"
      >
        <TextArea
          value={(value.accept ?? []).join("\n")}
          rows={2}
          spellCheck={false}
          onChange={(e) => onChange({ ...value, accept: e.target.value.split("\n") })}
          className={`${BOX} font-mono`}
        />
      </Field>
      <label className="flex items-center gap-2 text-[13px]">
        <input
          type="checkbox"
          checked={value.exact === true}
          onChange={(e) => onChange({ ...value, exact: e.target.checked })}
        />
        Exact: letter for letter
      </label>
    </div>
  );
}

function Steps({ steps, onChange }: { steps: string[]; onChange: (steps: string[]) => void }) {
  const add = useRef<HTMLButtonElement>(null);
  return (
    <div className="flex flex-col gap-2">
      <p className="text-[12.5px] text-ink-3">
        Write the steps in their right order; a learner gets them shuffled.
      </p>
      {steps.map((step, at) => {
        const n = at + 1;
        return (
          // biome-ignore lint/suspicious/noArrayIndexKey: a step has no identity beyond its place
          <div key={at} className="flex items-center gap-2">
            <span className="w-4 font-mono text-[12px] text-ink-3">{n}</span>
            <input
              aria-label={`Step ${n}`}
              value={step}
              onChange={(e) => onChange(steps.map((s, i) => (i === at ? e.target.value : s)))}
              className={`${BOX} h-9 flex-1`}
            />
            <button
              type="button"
              aria-label={`Remove step ${n}`}
              disabled={steps.length <= LIMITS.steps.least}
              onClick={() => {
                add.current?.focus();
                onChange(steps.filter((_, i) => i !== at));
              }}
              className={SMALL}
            >
              Remove
            </button>
          </div>
        );
      })}
      <button
        ref={add}
        type="button"
        disabled={steps.length >= LIMITS.steps.most}
        onClick={() => onChange([...steps, ""])}
        className="self-start text-[13px] font-medium text-sel disabled:opacity-40"
      >
        + Step
      </button>
    </div>
  );
}

/** A number typed as text, so "0." survives the keystroke; empty or unreadable is no number. */
function NumberField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: number | null;
  onChange: (value: number | null) => void;
}) {
  const [text, setText] = useState(value === null ? "" : String(value));
  return (
    <Field label={label} className={LABEL}>
      <TextInput
        inputMode="decimal"
        value={text}
        onChange={(e) => {
          setText(e.target.value);
          const read = Number(e.target.value);
          onChange(e.target.value.trim() === "" || Number.isNaN(read) ? null : read);
        }}
        className={`${BOX} h-10`}
      />
    </Field>
  );
}
