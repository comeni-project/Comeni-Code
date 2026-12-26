// The selected stop, explained without leaving the route — the roadmap.sh pattern (L4, M3P4.3).
//
// Everything here is stored content: the claim, the level and the time from the node, the needs
// and unlocks from this route's own links, and the reasons from the links themselves (M2P2.2).
// What the board also shows — questions answered, the problem that proves it, "in progress" —
// needs learner records (T7) and problems (M6), so it is not drawn.
import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import type { RouteOut, StopOut } from "../api/schema";
import { shownLevel } from "../common/format";
import { useRouteParams, withRoute } from "../common/url";
import { SECONDARY } from "../layout/buttons";
import type { Layout } from "./layout";

function Names({
  label,
  ids,
  titles,
}: {
  label: string;
  ids: readonly string[];
  titles: Map<string, string>;
}) {
  return (
    <>
      <dt className="text-ink-3">{label}</dt>
      <dd>
        {ids.length === 0
          ? "nothing on this route"
          : ids.map((id) => titles.get(id) ?? id).join(", ")}
      </dd>
    </>
  );
}

/** Whether a box that scrolls has more below what shows, so its bottom edge can fade. */
function useMoreBelow(key: string) {
  const box = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState(false);
  const check = useCallback(() => {
    const area = box.current;
    if (area !== null) setMore(area.scrollHeight - area.scrollTop - area.clientHeight > 2);
  }, []);
  useEffect(() => {
    // A new stop brings new content to measure.
    if (key === "") return;
    check();
    const area = box.current;
    if (area === null || typeof ResizeObserver === "undefined") return;
    const watcher = new ResizeObserver(check);
    watcher.observe(area);
    return () => watcher.disconnect();
  }, [check, key]);
  return { box, more, check };
}

export function StopPanel({
  route,
  drawn,
  stop,
  onClose,
}: {
  route: RouteOut;
  drawn: Layout;
  stop: StopOut;
  onClose: () => void;
}) {
  const titles = new Map(route.stops.map((one) => [one.id, one.title]));
  // Links carry the URL's own known, never what the evidence added to the route (M8.2 D2).
  const { known: urlKnown } = useRouteParams();
  const { box, more, check } = useMoreBelow(stop.id);

  // The title and the action stay put on a wide screen; a stop with many reasons scrolls between.
  return (
    <aside
      aria-label={stop.title}
      className="flex flex-col elevated rounded-panel border border-border bg-surface"
    >
      <div className="flex items-start justify-between gap-3 px-[18px] pt-[18px] pb-3">
        <h2 className="text-[20px] leading-tight font-semibold">{stop.title}</h2>
        <button
          type="button"
          aria-label="Close"
          onClick={onClose}
          className="-mt-1 -mr-1.5 flex size-8 shrink-0 items-center justify-center rounded-control text-ink-3 hover:bg-bg hover:text-ink"
        >
          <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
            <path d="M2 2l10 10M12 2L2 12" className="stroke-current" strokeWidth={1.6} />
          </svg>
        </button>
      </div>
      <div
        ref={box}
        onScroll={check}
        data-panel-body
        className={`flex flex-col gap-3 px-[18px] pb-3 *:shrink-0 lg:max-h-[340px] lg:overflow-y-auto ${
          more ? "lg:[mask-image:linear-gradient(to_bottom,black_calc(100%-48px),transparent)]" : ""
        }`}
      >
        <p className="text-[14px] leading-normal">{stop.claim}</p>

        <dl className="grid grid-cols-[auto_1fr] gap-x-3.5 gap-y-1.5 text-[13px]">
          <dt className="text-ink-3">Level</dt>
          <dd>{shownLevel(stop.level)}</dd>
          <dt className="text-ink-3">Time</dt>
          <dd>{stop.minutes} min</dd>
          <Names label="Needs" ids={drawn.graph.needs(stop.id)} titles={titles} />
          <Names label="Unlocks" ids={drawn.graph.neededBy(stop.id)} titles={titles} />
        </dl>

        <div className="flex flex-col gap-1.5 rounded-[9px] bg-line-soft px-3 py-2.5">
          <span className="text-[12px] font-semibold">Why it's on this route</span>
          {stop.needed_by.length === 0 ? (
            <p className="text-[13px] text-ink-2">
              {route.goals.includes(stop.id)
                ? "It is your goal — the route is built back from it."
                : "It's one to go over again."}
            </p>
          ) : (
            <ul className="flex flex-col gap-2">
              {stop.needed_by.map((needing) => (
                <li key={needing.id} className="flex flex-col gap-0.5">
                  <span className="text-[12px] font-medium text-ink-2">
                    {needing.title} needs it
                  </span>
                  <span className="text-[13px] text-ink">{needing.reason}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
      <div className="px-[18px] pt-2 pb-[18px]">
        <Link to={withRoute(`/node/${stop.id}`, route.goals, urlKnown)} className={SECONDARY}>
          Open page
        </Link>
      </div>
    </aside>
  );
}
