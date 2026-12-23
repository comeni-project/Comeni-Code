// The account forms' one look of a labelled input (M4S.3): ui/Field with its input styled, its hint
// and allauth's sentences about it. A preset of the one field, not a second one.
import { Field, TextInput } from "../ui/Field";

interface FormFieldProps {
  label: string;
  type?: "email" | "password" | "text";
  value: string;
  onChange?: ((value: string) => void) | undefined;
  hint?: string | undefined;
  errors?: readonly string[] | undefined;
  locked?: boolean;
  autoComplete?: string | undefined;
}

export function FormField(props: FormFieldProps) {
  const { label, type = "text", value, onChange, hint, errors = [], locked = false } = props;
  const wrong = errors.length > 0;
  return (
    <Field
      label={label}
      hint={hint}
      errors={errors}
      className="flex flex-col gap-1.5"
      labelClassName="text-[13px] font-medium"
    >
      <TextInput
        type={type}
        value={value}
        readOnly={locked}
        autoComplete={props.autoComplete}
        onChange={(event) => onChange?.(event.target.value)}
        className={`h-10 rounded-control border px-3 text-[14px] outline-none focus:border-sel ${
          locked ? "bg-bg text-ink-2" : "bg-surface"
        } ${wrong ? "border-open" : "border-border-2"}`}
      />
    </Field>
  );
}
