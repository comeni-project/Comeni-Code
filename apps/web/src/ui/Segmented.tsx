// Code's one segmented control (part 11 spec, W2): one of a few, from real radio inputs, so it is one
// tab stop and its options are chosen with the arrow keys. A key is a string, a number or a boolean;
// an option's label may depend on whether it is chosen.
import { type ReactNode, useId } from "react";

export type SegmentedSize = "sm" | "md";

const SIZES: Record<SegmentedSize, string> = {
  sm: "px-[13px] py-[5px] text-[12.5px]",
  md: "px-3.5 py-1.5 text-[13px]",
};

export interface SegmentedOption<T> {
  key: T;
  label: ReactNode | ((chosen: boolean) => ReactNode);
  /** What a screen reader says, when the label alone is not enough. */
  name?: string;
}

export function Segmented<T extends string | number | boolean>({
  label,
  options,
  value,
  onChange,
  disabled = () => false,
  size = "sm",
  className = "",
}: {
  label: string;
  options: readonly SegmentedOption<T>[];
  value: T;
  onChange: (key: T) => void;
  disabled?: (key: T) => boolean;
  size?: SegmentedSize;
  className?: string;
}) {
  const name = useId();
  return (
    <fieldset
      className={`flex w-fit gap-0.5 rounded-control border border-border bg-bg p-[3px] ${className}`.trim()}
    >
      <legend className="sr-only">{label}</legend>
      {options.map((option) => {
        const chosen = value === option.key;
        const shown = typeof option.label === "function" ? option.label(chosen) : option.label;
        return (
          <label
            key={String(option.key)}
            className={`cursor-pointer rounded-[7px] ${SIZES[size]} has-[:disabled]:cursor-default has-[:disabled]:opacity-50 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-sel ${
              chosen ? "bg-surface font-semibold text-ink shadow-sm" : "text-ink-2"
            }`}
          >
            <input
              type="radio"
              name={name}
              className="sr-only"
              checked={chosen}
              disabled={disabled(option.key)}
              aria-label={option.name}
              onChange={() => onChange(option.key)}
            />
            {shown}
          </label>
        );
      })}
    </fieldset>
  );
}
