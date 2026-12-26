// The first screen: what the learner already knows, named by the route's own topics (M8.3 P3).
import { useState } from "react";
import type { RouteOut } from "../api/schema";
import { shownLevel } from "../common/format";
import { PRIMARY } from "../layout/buttons";
import { choices } from "./next";

const NEW = "new";

export function LevelChoice({
  route,
  onChoose,
}: {
  route: RouteOut;
  /** The level, or null for someone new to all of it. */
  onChoose: (level: string | null) => void;
}) {
  const [chosen, setChosen] = useState<string | null>(null);
  const option = (value: string, name: string, topics?: string) => (
    <label
      key={value}
      className={`flex cursor-pointer flex-col gap-0.5 rounded-xl border px-5 py-3.5 has-focus-visible:outline-2 has-focus-visible:outline-sel ${
        chosen === value ? "border-sel bg-sel-soft" : "border-border-2 bg-surface hover:border-sel"
      }`}
    >
      <input
        // own control: choice cards, each with its words
        type="radio"
        name="level"
        value={value}
        checked={chosen === value}
        onChange={() => setChosen(value)}
        className="sr-only"
      />
      <span className="text-[16px] font-medium">{name}</span>
      {topics && <span className="text-[13.5px] text-ink-2">{topics}</span>}
    </label>
  );
  return (
    <form
      className="flex flex-col gap-7"
      onSubmit={(event) => {
        event.preventDefault();
        if (chosen !== null) onChoose(chosen === NEW ? null : chosen);
      }}
    >
      <h1 id="know" className="text-[30px] font-semibold tracking-[-0.02em]">
        What do you already know?
      </h1>
      {/* own control: choice cards, each with its words */}
      <div role="radiogroup" aria-labelledby="know" className="flex flex-col gap-2.5">
        {option(NEW, "I'm new to this")}
        {choices(route).map(({ level, titles }) =>
          option(level, shownLevel(level), titles.join(", ")),
        )}
      </div>
      <button type="submit" disabled={chosen === null} className={`${PRIMARY} self-end`}>
        Continue
      </button>
    </form>
  );
}
