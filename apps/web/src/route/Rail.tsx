// Beside the route: what else can start now, and what is known (M8.8 spec, H2).
import { Link } from "react-router";
import type { StopOut } from "../api/schema";
import { SECONDARY } from "../layout/buttons";
import { useEvidence } from "../learner/useEvidence";
import { Bar } from "./Bar";
import { knownOf, StateMark, type Subject } from "./Outline";
import type { State } from "./states";

const CARD = "flex flex-col gap-2 elevated rounded-panel border border-border bg-surface p-5";
/** The rest are on the map and in the list. */
const MOST = 4;

export function AlsoReady({ stops, href }: { stops: StopOut[]; href: (id: string) => string }) {
  if (stops.length === 0) return null;
  return (
    <section className={CARD}>
      <h2 className="text-[15px] font-semibold">Also ready</h2>
      <ul aria-label="Also ready" className="flex flex-col">
        {stops.slice(0, MOST).map((stop) => (
          <li key={stop.id} className="border-t border-border">
            <Link to={href(stop.id)} className="flex items-center gap-3 py-3 hover:text-sel">
              <StateMark state="ready" />
              <span className="min-w-0 flex-1 text-[14.5px] font-medium">{stop.title}</span>{" "}
              <span className="shrink-0 text-[12.5px] text-ink-3">{stop.minutes} min</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function WhatYouKnow({
  subjects,
  states,
  test,
}: {
  subjects: Subject[];
  states: Map<string, State>;
  test: { name: string; href: string } | null;
}) {
  const { known } = useEvidence();
  return (
    <section className={CARD}>
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="text-[15px] font-semibold">What you know</h2>
        {known.size > 0 && (
          <Link to="/knowledge" className="text-[13px] font-medium text-sel hover:underline">
            {known.size === 1 ? "1 topic" : `All ${known.size} topics`}
          </Link>
        )}
      </div>
      <ul aria-label="What you know" className="flex flex-col">
        {subjects.map((subject) => {
          const done = knownOf(subject, states);
          return (
            <li key={subject.id} className="flex items-center gap-3 py-[7px] text-[13.5px]">
              <span className="min-w-0 flex-1">{subject.name}</span>
              <span className="w-[86px] shrink-0">
                <Bar done={done} total={subject.stops.length} />
              </span>
              <span className="w-[30px] shrink-0 text-right text-[12.5px] text-ink-3">
                {done}/{subject.stops.length}
              </span>
            </li>
          );
        })}
      </ul>
      {test !== null && (
        <Link to={test.href} className={`${SECONDARY} self-start`}>
          {test.name}
        </Link>
      )}
    </section>
  );
}
