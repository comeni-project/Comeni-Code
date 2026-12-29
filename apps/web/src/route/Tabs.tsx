// A learner's routes as tabs, each with how far along it is (M8.8 spec, H2).
import type { ReactNode } from "react";
import { Link, useSearchParams } from "react-router";
import { ApiUnreachable } from "../api/client";
import { useRoute } from "../api/queries";
import type { RouteOut } from "../api/schema";
import { withRoute } from "../common/url";
import { RouteGraph } from "../graph/RouteGraph";
import { useMenu } from "../layout/useMenu";
import { routeKey, tabsOf } from "../learner/routes";
import { useEvidence, useForgotten, useKnown } from "../learner/useEvidence";
import { Bar } from "./Bar";

const NONE: string[] = [];
const BOX =
  "flex w-[calc(50%-5px)] shrink-0 flex-col gap-[7px] rounded-[11px] px-3.5 py-[11px] sm:w-[212px]";

export const goalNames = (route: RouteOut) =>
  route.stops
    .filter((stop) => route.goals.includes(stop.id))
    .map((stop) => stop.title)
    .join(", ");

/** How many of the route's stops are still to learn, for this learner. */
function leftOf(whole: RouteOut, known: readonly string[], forgotten: readonly string[]): number {
  const { stops } = RouteGraph.ofRoute(whole).route(
    whole.goals,
    new Set(known),
    new Set(forgotten),
  );
  return [...stops].filter((id) => !known.includes(id)).length;
}

function Tab({ goals, urlKnown, open }: { goals: string[]; urlKnown: string[]; open: boolean }) {
  const [params] = useSearchParams();
  const known = useKnown(urlKnown);
  const forgotten = useForgotten(urlKnown);
  // The whole route, asked once whatever is learned; what is left is walked here, by the weaver's
  // rule (RouteGraph.route), so learning a topic asks the API nothing (the second audit).
  const route = useRoute(goals, NONE);
  if (route.error instanceof ApiUnreachable && route.error.status === 404) return null;
  const view = params.get("view");
  const href = withRoute("/route", goals, urlKnown);
  const left = route.data === undefined ? 0 : leftOf(route.data, known, forgotten);
  const total = route.data?.total ?? 0;
  const name = route.data === undefined ? goals.join(", ") : goalNames(route.data);
  return (
    <Link
      to={view === null ? href : `${href}&view=${view}`}
      aria-current={open ? "page" : undefined}
      className={`${BOX} ${open ? "border-[1.5px] border-ink bg-surface" : "border border-border-2 hover:border-sel"}`}
    >
      <span className="flex justify-between gap-2 text-[13.5px]">
        <span className="truncate font-semibold" title={name}>
          {name}
        </span>{" "}
        {route.data !== undefined && (
          <span className="shrink-0 text-ink-3">
            {total - left}/{total}
          </span>
        )}
      </span>
      <Bar done={total - left} total={total} />
    </Link>
  );
}

function Rest({ routes }: { routes: string[][] }) {
  const { open, setOpen, box, button } = useMenu();
  return (
    <div ref={box} className="relative shrink-0">
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="h-[52px] rounded-[11px] border border-border-2 px-4 text-[13.5px] font-medium text-ink-2 hover:border-sel"
      >
        {routes.length} more
      </button>
      {open && (
        <div className="absolute top-full right-0 z-10 mt-2 flex w-[230px] flex-col gap-1.5 rounded-panel *:w-full border border-border bg-surface p-2 shadow-[var(--float)]">
          {routes.map((goals) => (
            <Tab key={routeKey(goals)} goals={goals} urlKnown={NONE} open={false} />
          ))}
        </div>
      )}
    </div>
  );
}

export function Tabs({
  goals,
  urlKnown,
  children,
}: {
  goals: string[];
  urlKnown: string[];
  children: ReactNode;
}) {
  const { entries } = useEvidence();
  const { shown, rest } = tabsOf(entries, goals);
  return (
    <div className="flex flex-wrap items-center gap-2.5">
      <nav aria-label="Your routes" className="contents">
        {shown.map((route) => {
          const open = routeKey(route) === routeKey(goals);
          return (
            <Tab
              key={routeKey(route)}
              goals={route}
              urlKnown={open ? urlKnown : NONE}
              open={open}
            />
          );
        })}
        {rest.length > 0 && <Rest routes={rest} />}
        <Link
          to="/start"
          className="flex h-[52px] shrink-0 items-center gap-1.5 rounded-[11px] border border-dashed border-border-2 px-4 text-[13.5px] font-medium text-ink-2 hover:border-sel"
        >
          <span aria-hidden="true">+</span>New route
        </Link>
        <Link
          to="/explore"
          className="flex h-[52px] shrink-0 items-center px-2 text-[13.5px] font-medium text-ink-2 hover:text-ink"
        >
          Explore
        </Link>
      </nav>
      <div className="ml-auto">{children}</div>
    </div>
  );
}
