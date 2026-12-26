// A text box that keeps what you type while you type it: what it writes may read back otherwise
// (1. as 1), and the copy re-renders on every keystroke (M6CO.2). In a Field it takes its ids.
import { type ComponentProps, useState } from "react";
import { useWired } from "../../ui/Field";

export function TypedInput({
  value,
  onType,
  ...rest
}: Omit<ComponentProps<"input">, "value" | "onChange" | "id"> & {
  value: string;
  onType: (typed: string) => void;
}) {
  const [typing, setTyping] = useState<string | null>(null);
  return (
    <input
      {...useWired(rest)}
      type="text"
      spellCheck={false}
      value={typing ?? value}
      onFocus={() => setTyping(value)}
      onBlur={() => setTyping(null)}
      onChange={(e) => {
        setTyping(e.target.value);
        onType(e.target.value);
      }}
    />
  );
}
