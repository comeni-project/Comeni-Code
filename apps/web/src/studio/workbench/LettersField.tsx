import { Field, TextArea } from "../../ui/Field";
import { BOX, LABEL } from "../editing/bench";

/** A sequence block's letters (M4Q.2), on a page or in a stem. */
export function LettersField({
  value,
  onChange,
  label = "Letters",
}: {
  value: string;
  onChange: (value: string) => void;
  label?: string;
}) {
  return (
    <Field label={label} className={LABEL}>
      <TextArea
        value={value}
        rows={3}
        spellCheck={false}
        onChange={(e) => onChange(e.target.value)}
        className={`${BOX} font-mono`}
      />
    </Field>
  );
}
