// Code's one labelled field (part 11 spec, W2): a label, its control, a hint and errors, their ids
// wired. The control is a child and reads its id from context, so a text input, a textarea, a select
// and a custom editor are each a small control and a field never needs a variant.
import {
  createContext,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
  useContext,
  useId,
} from "react";

export interface FieldIds {
  id: string;
  /** The hint's and the errors' ids, for `aria-describedby`; undefined when there are none. */
  describedBy: string | undefined;
  invalid: boolean;
}

const FieldContext = createContext<FieldIds | null>(null);

/** The id a control inside a `Field` takes; outside one, an id of its own. */
export function useFieldId(): FieldIds {
  const own = useId();
  return useContext(FieldContext) ?? { id: own, describedBy: undefined, invalid: false };
}

export function Field({
  label,
  hint,
  errors = [],
  className = "flex flex-col gap-1.5",
  labelClassName = "text-[13px] font-medium",
  children,
}: {
  label: ReactNode;
  hint?: ReactNode | undefined;
  errors?: readonly string[] | undefined;
  className?: string;
  labelClassName?: string;
  children: ReactNode;
}) {
  const id = useId();
  const hintId = hint === undefined ? undefined : `${id}-hint`;
  const errorIds = errors.map((_, at) => `${id}-error-${at}`);
  const describedBy = [hintId, ...errorIds].filter(Boolean).join(" ") || undefined;
  return (
    <FieldContext.Provider value={{ id, describedBy, invalid: errors.length > 0 }}>
      <div className={className}>
        <label htmlFor={id} className={labelClassName}>
          {label}
        </label>
        {children}
        {hint !== undefined && (
          <span id={hintId} className="text-[12.5px] text-ink-3">
            {hint}
          </span>
        )}
        {errors.map((error, at) => (
          <span key={error} id={errorIds[at]} className="text-[12.5px] text-open">
            {error}
          </span>
        ))}
      </div>
    </FieldContext.Provider>
  );
}

function useWired(): {
  id: string;
  "aria-describedby": string | undefined;
  "aria-invalid": boolean;
} {
  const { id, describedBy, invalid } = useFieldId();
  return { id, "aria-describedby": describedBy, "aria-invalid": invalid };
}

export function TextInput(props: Omit<InputHTMLAttributes<HTMLInputElement>, "id">) {
  return <input {...useWired()} {...props} />;
}

export function TextArea(props: Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "id">) {
  return <textarea {...useWired()} {...props} />;
}

export function Select(props: Omit<SelectHTMLAttributes<HTMLSelectElement>, "id">) {
  return <select {...useWired()} {...props} />;
}
