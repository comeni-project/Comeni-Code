// The List view: every topic of the route by subject, each with its state (M8.8 spec, H2).
import { Link } from "react-router";
import type { RouteOut, StopOut } from "../api/schema";
import type { State } from "./states";

/** The route's stops by subject, in the order the map draws its lines. */
export function subjects(route: RouteOut, order: string[]) {
  return order.map((id) => {
    const stops = route.stops.filter((stop) => stop.region.id === id);
    return { id, name: stops[0]?.region.name ?? id, stops };
  });
}
export type Subject = ReturnType<typeof subjects>[number];

export const knownOf = (subject: Subject, states: Map<string, State>) =>
  subject.stops.filter((stop) => states.get(stop.id) === "known").length;

const SAID: Record<State, string> = {
  known: ", known",
  behind: ", not needed now",
  next: ", up next",
  ready: ", ready",
  later: "",
};

export function StateMark({ state }: { state: State }) {
  if (state === "known") {
    return (
      <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-settled">
        <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true">
          <path
            d="M2.5 6.5 5 9l4.5-5.5"
            className="stroke-surface"
            strokeWidth={1.8}
            strokeLinecap="round"
          />
        </svg>
      </span>
    );
  }
  const ring =
    state === "next" || state === "ready"
      ? "border-sel"
      : `border-border-2 ${state === "later" ? "border-dashed" : ""}`;
  return <span className={`size-5 shrink-0 rounded-full border-2 ${ring}`} />;
}

function Topic({ stop, state, href }: { stop: StopOut; state: State; href: string }) {
  const open = state === "next" || state === "ready";
  return (
    <li>
      <Link
        to={href}
        className={`flex items-center gap-[11px] rounded-[9px] border-[1.5px] px-3 py-[9px] ${
          state === "next" ? "border-sel bg-sel-soft" : "border-transparent hover:bg-bg"
        }`}
      >
        <StateMark state={state} />
        <span className={`min-w-0 flex-1 text-[14px] ${open ? "font-semibold" : "text-ink-2"}`}>
          {stop.title}
          <span className="sr-only">{SAID[state]}</span>
        </span>{" "}
        {open && (
          <span
            aria-hidden="true"
            className={`shrink-0 text-[12.5px] text-sel ${state === "next" ? "font-semibold" : ""}`}
          >
            {state === "next" ? "Up next" : "Ready"}
          </span>
        )}
        {(open || state === "later") && (
          <span className="w-[42px] shrink-0 text-right text-[12px] text-ink-3">
            {stop.minutes} min
          </span>
        )}
      </Link>
    </li>
  );
}

export function Outline({
  subjects,
  states,
  href,
}: {
  subjects: Subject[];
  states: Map<string, State>;
  href: (id: string) => string;
}) {
  return (
    <div className="gap-4 sm:columns-2">
      {subjects.map((subject) => (
        <section
          key={subject.id}
          aria-label={subject.name}
          className="mb-4 flex break-inside-avoid flex-col gap-1 rounded-[11px] border border-border px-2 pt-3.5 pb-2"
        >
          <div className="flex items-baseline justify-between gap-3 px-3 pb-1.5">
            <h2 className="text-[15px] font-semibold">{subject.name}</h2>
            <span className="text-[12.5px] text-ink-3">
              {knownOf(subject, states)}/{subject.stops.length}
            </span>
          </div>
          <ul className="flex flex-col">
            {subject.stops.map((stop) => (
              <Topic
                key={stop.id}
                stop={stop}
                state={states.get(stop.id) ?? "later"}
                href={href(stop.id)}
              />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
