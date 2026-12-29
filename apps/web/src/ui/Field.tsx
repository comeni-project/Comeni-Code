// Code's one labelled field (part 11 spec, W2): a label, its control, a hint and errors, their ids
// wired. The control is a child and reads its id from context, so a text input, a textarea, a select
// and a custom editor are each a small control and a field never needs a variant.
import { type ComponentProps, createContext, type ReactNode, useContext, useId } from "react";

export interface FieldIds {
  id: string;
  /** The hint's and the errors' ids, for `aria-describedby`; undefined when there are none. */
  describedBy: string | undefined;
  invalid: boolean;
  /** What the field says, for `FieldNotes` to draw where its page lays them out (part 6, D3). */
  hint?: ReactNode;
  errors?: readonly string[];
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
  hint,
  errors = [],
  children,
}: {
  /** What the field says of itself; `FieldNotes` draws it, and its control is described by it. */
  hint?: ReactNode | undefined;
  /** What is wrong with it; its control is described by them and marked invalid. */
  errors?: readonly string[] | undefined;
  children: ReactNode;
}) {
  const id = useId();
  const ids = [
    ...(hasHint(hint) ? [`${id}-hint`] : []),
    ...errors.map((_, at) => `${id}-error-${at}`),
  ];
  return (
    <FieldContext.Provider
      value={{
        id,
        describedBy: ids.join(" ") || undefined,
        invalid: errors.length > 0,
        hint,
        errors,
      }}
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

/** Whether there is a hint to say: nothing, null and false are none. */
export const hasHint = (hint: ReactNode | undefined): boolean =>
  hint !== undefined && hint !== null && hint !== false;

const HINT = "text-[12.5px] text-ink-3";
const ERROR = "text-[12.5px] text-open";

/** The hint and the errors of the field they are in, with the ids its control names: `Field`'s,
 * and a field its page lays out (with `FieldScope`) draws them with this. Given none, it draws
 * its scope's. */
export function FieldNotes({
  hint,
  errors,
  hintClassName = HINT,
  errorClassName = ERROR,
}: {
  hint?: ReactNode | undefined;
  errors?: readonly string[] | undefined;
  hintClassName?: string | undefined;
  errorClassName?: string | undefined;
}) {
  const scope = useFieldId();
  const { id } = scope;
  // Given nothing (undefined), the scope's; given null, none.
  hint = hint === undefined ? scope.hint : hint;
  errors = errors === undefined ? (scope.errors ?? []) : errors;
  return (
    <>
      {hasHint(hint) && (
        <span id={`${id}-hint`} className={hintClassName}>
          {hint}
        </span>
      )}
      {errors.map((error, at) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: an error is its place; two may read alike
        <span key={at} id={`${id}-error-${at}`} className={errorClassName}>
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
  hintClassName = HINT,
  errorClassName = ERROR,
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
    <FieldScope hint={hint} errors={errors}>
      <span className={className}>
        <FieldLabel className={labelClassName}>{label}</FieldLabel>
        {children}
        <FieldNotes
          hint={hint}
          errors={errors}
          hintClassName={hintClassName}
          errorClassName={errorClassName}
        />
      </span>
    </FieldScope>
  );
}

interface Wiring {
  "aria-describedby"?: string | undefined;
  "aria-invalid"?: ComponentProps<"input">["aria-invalid"];
}

/** A control's id, description and validity from its field, the caller's own description kept
 * beside the field's and its own `aria-invalid` taken as said. */
export function useWired<P extends Wiring>(
  props: P,
): P & { id: string; "aria-describedby": string | undefined } {
  const { id, describedBy, invalid } = useFieldId();
  const described = [describedBy, props["aria-describedby"]].filter(Boolean).join(" ") || undefined;
  return {
    ...props,
    id,
    "aria-describedby": described,
    "aria-invalid": props["aria-invalid"] ?? invalid,
  };
}

export function TextInput(props: Omit<ComponentProps<"input">, "id">) {
  return <input {...useWired(props)} />;
}

export function TextArea(props: Omit<ComponentProps<"textarea">, "id">) {
  return <textarea {...useWired(props)} />;
}

export function Select(props: Omit<ComponentProps<"select">, "id">) {
  return <select {...useWired(props)} />;
}
