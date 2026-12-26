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

/** The ids of one field, for controls and a label laid out by their own page (a label beside a
 * toolbar); `Field` is this with its usual layout. */
export function FieldScope({
  hint = false,
  errors = 0,
  children,
}: {
  hint?: boolean;
  errors?: number;
  children: ReactNode;
}) {
  const id = useId();
  const ids = [
    ...(hint ? [`${id}-hint`] : []),
    ...Array.from({ length: errors }, (_, at) => `${id}-error-${at}`),
  ];
  return (
    <FieldContext.Provider
      value={{ id, describedBy: ids.join(" ") || undefined, invalid: errors > 0 }}
    >
      {children}
    </FieldContext.Provider>
  );
}

/** The label of the field it is in. */
export function FieldLabel({
  className,
  children,
}: {
  className?: string | undefined;
  children: ReactNode;
}) {
  const { id } = useFieldId();
  return (
    <label htmlFor={id} className={className}>
      {children}
    </label>
  );
}

/** The hint and the errors of the field they are in, with the ids its control names. */
function Said({
  hint,
  errors,
  hintClassName,
  errorClassName,
}: {
  hint: ReactNode | undefined;
  errors: readonly string[];
  hintClassName: string;
  errorClassName: string;
}) {
  const { id } = useFieldId();
  return (
    <>
      {hint !== undefined && (
        <span id={`${id}-hint`} className={hintClassName}>
          {hint}
        </span>
      )}
      {errors.map((error, at) => (
        <span key={error} id={`${id}-error-${at}`} className={errorClassName}>
          {error}
        </span>
      ))}
    </>
  );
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
  return (
    <FieldScope hint={hint !== undefined} errors={errors.length}>
      <span className={className}>
        <FieldLabel className={labelClassName}>{label}</FieldLabel>
        {children}
        <Said
          hint={hint}
          errors={errors}
          hintClassName={hintClassName}
          errorClassName={errorClassName}
        />
      </span>
    </FieldScope>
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
