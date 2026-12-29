import type { FigureOut, TryQuestion } from "../../api/schema";
import { byItsFigure } from "../../body/grading";
import { Field, Select, TextArea } from "../../ui/Field";
import { BOX, LABEL } from "../editing/bench";
import { AnswerEditor } from "./AnswerEditor";

export function TryEditor({
  question,
  onChange,
  figures = [],
  onCompose,
  onNewFigure,
}: {
  question: TryQuestion;
  onChange: (question: TryQuestion) => void;
  /** The node's figures, which the question may show, be answered by, or offer as options. */
  figures?: FigureOut[];
  /** Opens the chosen figure in the composer (M6CO.1). */
  onCompose?: (stem: string) => void;
  /** Makes a figure for this question in the composer (M6FA.7); absent for an unsaved one. */
  onNewFigure?: () => void;
}) {
  // A figure with a task answers a figure question and nothing else (CS1029, M6FA.1).
  const tasked = figures.filter((f) => f.interact);
  const plain = figures.filter((f) => !f.interact).map((f) => f.stem);
  const kind = question.answer.kind;
  /** A figure question is answered by the figure it shows (M6FA.3). */
  const answeredBy = (stem: string | null) =>
    onChange({ ...question, figure: stem, answer: { kind: "figure", figure: stem ?? "" } });
  return (
    <>
      <Field label="Question" className={LABEL}>
        <TextArea
          value={question.ask}
          rows={2}
          onChange={(e) => onChange({ ...question, ask: e.target.value })}
          className={BOX}
        />
      </Field>
      {!byItsFigure(question.answer) && (
        <Field label="Figure" className={LABEL}>
          <Select
            value={question.figure ?? ""}
            onChange={(e) => onChange({ ...question, figure: e.target.value || null })}
            className={`${BOX} h-10 font-mono text-[13px]`}
          >
            <option value="">No figure</option>
            {plain.map((stem) => (
              <option key={stem} value={stem}>
                {stem}
              </option>
            ))}
          </Select>
        </Field>
      )}
      {question.figure && !byItsFigure(question.answer) && onCompose && (
        <button
          type="button"
          className="self-start text-[12.5px] font-medium text-sel hover:text-ink"
          onClick={() => onCompose(question.figure as string)}
        >
          Edit in the composer
        </button>
      )}
      <AnswerEditor
        value={question.answer}
        onChange={(answer) =>
          // A figure question keeps no figure that lacks a task; another kind none that has one.
          onChange({
            ...question,
            answer,
            figure:
              answer.kind === kind ||
              (!byItsFigure(answer) && plain.includes(question.figure ?? ""))
                ? (question.figure ?? null)
                : null,
          })
        }
        figures={{
          tasked,
          plain,
          chosen: byItsFigure(question.answer) ? (question.figure ?? null) : null,
          onChoose: (stem) => answeredBy(stem || null),
          ...(onNewFigure ? { onNew: onNewFigure } : {}),
          ...(onCompose ? { onOpen: onCompose } : {}),
        }}
      />
      <Field
        label="Hints"
        className={LABEL}
        hint="One per line, gentlest first."
        hintClassName="text-[12.5px] font-normal text-ink-3"
      >
        <TextArea
          value={question.hints.join("\n")}
          rows={2}
          onChange={(e) => onChange({ ...question, hints: e.target.value.split("\n") })}
          className={BOX}
        />
      </Field>
      <Field label="Rationale" className={LABEL}>
        <TextArea
          value={question.rationale}
          rows={2}
          onChange={(e) => onChange({ ...question, rationale: e.target.value })}
          className={BOX}
        />
      </Field>
    </>
  );
}
