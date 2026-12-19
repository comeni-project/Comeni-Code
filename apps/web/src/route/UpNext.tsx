// What to do now: one topic, and the page's one big button (M8.8 spec, H2).
import { Link } from "react-router";
import type { StopOut } from "../api/schema";
import { PRIMARY, SECONDARY } from "../layout/buttons";

const CARD =
  "flex flex-col gap-x-7 gap-y-4 elevated rounded-panel border-[1.5px] bg-surface px-5 py-5 sm:flex-row sm:items-center sm:px-7 sm:py-6";

/** Its minutes, and what it opens up: one topic by name, more by number. */
function facts(stop: StopOut): string {
  const [first, ...more] = stop.needed_by;
  return [
    `${stop.minutes} min`,
    ...(first === undefined
      ? []
      : [`unlocks ${more.length === 0 ? first.title : `${more.length + 1} topics`}`]),
  ].join(" · ");
}

export function UpNext({ stop, href }: { stop: StopOut; href: string }) {
  return (
    <section aria-label="Up next" className={`${CARD} border-sel`}>
      <div className="flex min-w-0 flex-1 flex-col gap-[7px]">
        <span className="text-[13px] font-semibold text-sel">Up next</span>
        <h2 className="text-[27px] leading-tight font-semibold tracking-[-0.02em]">{stop.title}</h2>
        <p className="max-w-[62ch] text-[15px] leading-normal text-ink-2">{stop.claim}</p>
        <span className="text-[13px] text-ink-3">{facts(stop)}</span>
      </div>
      <Link to={href} className={`${PRIMARY} shrink-0`}>
        Continue
      </Link>
    </section>
  );
}

export function Finished({ name, test }: { name: string; test: string | null }) {
  return (
    <section aria-label="Up next" className={`${CARD} border-border`}>
      <div className="flex min-w-0 flex-1 flex-col gap-[7px]">
        <h2 className="text-[27px] leading-tight font-semibold tracking-[-0.02em]">
          Route finished
        </h2>
        <p className="text-[15px] text-ink-2">Nothing left to learn on the way to {name}.</p>
      </div>
      <div className="flex shrink-0 items-center gap-2.5">
        {test !== null && (
          <Link to={test} className={PRIMARY}>
            Test yourself
          </Link>
        )}
        <Link to="/start" className={SECONDARY}>
          Learn something else
        </Link>
      </div>
    </section>
  );
}
