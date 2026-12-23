// Code's one labelled field (part 11 spec, W2): a label, its control, a hint and errors, their ids
// wired. The control is a child and reads its id from context, so a text input, a textarea, a select
// and a custom editor are each a small control and a field never needs a variant.
import { type ComponentProps, createContext, type ReactNode, useContext, useId } from "react";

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
  className,
  labelClassName,
  hintClassName = "text-[12.5px] text-ink-3",
  errorClassName = "text-[12.5px] text-open",
  children,
}: {
  label: ReactNode;
  hint?: ReactNode | undefined;
  errors?: readonly string[] | undefined;
  /** The field's layout, as the label that wrapped it had: inline unless it says otherwise. */
  className?: string | undefined;
  labelClassName?: string | undefined;
  hintClassName?: string | undefined;
  errorClassName?: string | undefined;
  children: ReactNode;
}) {
  const id = useId();
  const hintId = hint === undefined ? undefined : `${id}-hint`;
  const errorIds = errors.map((_, at) => `${id}-error-${at}`);
  const describedBy = [hintId, ...errorIds].filter(Boolean).join(" ") || undefined;
  return (
    <FieldContext.Provider value={{ id, describedBy, invalid: errors.length > 0 }}>
      <span className={className}>
        <label htmlFor={id} className={labelClassName}>
          {label}
        </label>
        {children}
        {hint !== undefined && (
          <span id={hintId} className={hintClassName}>
            {hint}
          </span>
        )}
        {errors.map((error, at) => (
          <span key={error} id={errorIds[at]} className={errorClassName}>
            {error}
          </span>
        ))}
      </span>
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

export function TextInput(props: Omit<ComponentProps<"input">, "id">) {
  return <input {...useWired()} {...props} />;
}

export function TextArea(props: Omit<ComponentProps<"textarea">, "id">) {
  return <textarea {...useWired()} {...props} />;
}

export function Select(props: Omit<ComponentProps<"select">, "id">) {
  return <select {...useWired()} {...props} />;
}
