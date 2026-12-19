// The first screen of a self-test (M8.7 spec, S1): what to cover, and how many questions.
import { useState } from "react";
import type { StopOut } from "../api/schema";
import { PRIMARY } from "../layout/buttons";
import { useFocusHere } from "../layout/Failed";
import { lengths, testable } from "./assemble";

const shownTopics = (count: number) => `${count} ${count === 1 ? "topic" : "topics"}`;
const shownQuestions = (count: number) => `${count} questions`;

export function TestStart({
  stops,
  known,
  onStart,
}: {
  /** The whole route's. */
  stops: readonly StopOut[];
  known: ReadonlySet<string>;
  onStart: (stops: StopOut[], length: number) => void;
}) {
  const whole = testable(stops);
  const scopes = [
    { name: "What I've done so far", stops: whole.filter((stop) => known.has(stop.id)) },
    { name: "The whole route", stops: whole },
  ].filter((scope) => scope.stops.length > 0);
  // Until one is chosen, the first there is: the log may arrive after the page.
  const [chosen, setChosen] = useState<string | null>(null);
  const [wanted, setWanted] = useState(0);
  const here = useFocusHere<HTMLHeadingElement>();
  const scope = scopes.find((one) => one.name === chosen) ?? scopes[0];
  if (scope === undefined) return null;
  const offered = lengths(scope.stops);
  const length = offered.includes(wanted) ? wanted : (offered[0] as number);
  return (
    <form
      className="flex flex-col gap-7"
      onSubmit={(event) => {
        event.preventDefault();
        onStart(scope.stops, length);
      }}
    >
      <h1
        ref={here}
        tabIndex={-1}
        id="cover"
        className="text-[30px] font-semibold tracking-[-0.02em] outline-none"
      >
        Test yourself
      </h1>
      <div role="radiogroup" aria-labelledby="cover" className="flex flex-col gap-2.5">
        {scopes.map((one) => (
          <label
            key={one.name}
            className={`flex cursor-pointer items-center gap-3 rounded-xl border px-5 py-4 has-focus-visible:outline-2 has-focus-visible:outline-sel ${
              one === scope
                ? "border-sel bg-sel-soft"
                : "border-border-2 bg-surface hover:border-sel"
            }`}
          >
            <input
              type="radio"
              name="scope"
              checked={one === scope}
              onChange={() => setChosen(one.name)}
              className="sr-only"
            />
            <span className="flex-1 text-[16px] font-medium">{one.name}</span>{" "}
            <span className="text-[13.5px] text-ink-2">{shownTopics(one.stops.length)}</span>
          </label>
        ))}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <fieldset className="m-0 flex rounded-control border border-border bg-bg p-[3px]">
          <legend className="sr-only">How many questions</legend>
          {offered.map((count) => (
            <label
              key={count}
              className={`cursor-pointer rounded-[7px] px-3.5 py-1.5 text-[13px] has-focus-visible:outline-2 has-focus-visible:outline-sel ${
                count === length ? "bg-surface font-semibold text-ink shadow-sm" : "text-ink-2"
              }`}
            >
              <input
                type="radio"
                name="length"
                aria-label={shownQuestions(count)}
                checked={count === length}
                onChange={() => setWanted(count)}
                className="sr-only"
              />
              {count === length ? shownQuestions(count) : count}
            </label>
          ))}
        </fieldset>
        <button type="submit" className={PRIMARY}>
          Start
        </button>
      </div>
    </form>
  );
}
