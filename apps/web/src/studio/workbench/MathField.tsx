import { Formula } from "../../node/Formula";
import { Field, TextArea } from "../../ui/Field";

export function MathField({
  value,
  onChange,
  label = "TeX",
}: {
  value: string;
  onChange: (value: string) => void;
  label?: string;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <Field label={label} labelClassName="text-[13px] font-medium" className="contents">
        <TextArea
          value={value}
          onChange={(event) => onChange(event.target.value)}
          rows={Math.min(8, Math.max(2, value.split("\n").length + 1))}
          spellCheck={false}
          className="rounded-control border border-border-2 bg-surface px-3 py-2 font-mono text-[13.5px] leading-[1.6] outline-none focus:border-sel"
        />
      </Field>
      {value.trim() !== "" && <Formula tex={value} display />}
    </div>
  );
}
