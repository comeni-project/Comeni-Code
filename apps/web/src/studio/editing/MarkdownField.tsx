// A block's Markdown (M4K.3): a labelled text box and the board's B, I, Link and Math (M6MX.1),
// each wrapping the selection.
import { type ReactNode, useRef } from "react";
import { FieldLabel, FieldNotes, FieldScope, hasHint, TextArea } from "../../ui/Field";
import { wrap } from "./markdown";

const MARKS = [
  { label: "Bold", shown: <b>B</b>, before: "**", after: "**" },
  { label: "Italic", shown: <i>I</i>, before: "*", after: "*" },
  { label: "Link", shown: "Link", before: "[", after: "](https://)" },
  { label: "Math", shown: "Math", before: "$", after: "$" },
] as const;

const FORMULA = "A formula is written $…$; write a dollar sign as \\$.";

export function MarkdownField({
  value,
  onChange,
  label = "Markdown",
  hint = FORMULA,
  errors = [],
}: {
  value: string;
  onChange: (value: string) => void;
  label?: string;
  hint?: ReactNode;
  errors?: readonly string[];
}) {
  const box = useRef<HTMLTextAreaElement>(null);
  const mark = (before: string, after: string) => {
    const area = box.current;
    if (area === null) return;
    const next = wrap(value, area.selectionStart, area.selectionEnd, before, after);
    onChange(next.text);
    requestAnimationFrame(() => {
      area.focus();
      area.setSelectionRange(next.start, next.end);
    });
  };
  return (
    <FieldScope hint={hasHint(hint)} errors={errors.length}>
      <div className="flex flex-col gap-1.5">
        <div className="flex items-center justify-between">
          <FieldLabel className="text-[13px] font-medium">{label}</FieldLabel>
          <div className="flex gap-0.5">
            {MARKS.map((m) => (
              <button
                key={m.label}
                type="button"
                aria-label={m.label}
                onClick={() => mark(m.before, m.after)}
                className="rounded-[6px] px-2 py-0.5 text-[12.5px] text-ink-2 hover:bg-bg"
              >
                {m.shown}
              </button>
            ))}
          </div>
        </div>
        <TextArea
          ref={box}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          rows={Math.min(16, Math.max(4, value.split("\n").length + 1))}
          className="rounded-control border border-border-2 bg-surface px-3 py-2 text-[14.5px] leading-[1.6] outline-none focus:border-sel"
        />
        <FieldNotes hint={hint} errors={errors} hintClassName="text-[11.5px] text-ink-3" />
      </div>
    </FieldScope>
  );
}
