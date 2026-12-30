// The Route page (L4), which is also a returning learner's Home (L3; M8.8 spec, H1, H2): what is
// next, the whole route with what is done, and what else can start.
//
// Everything is in the URL — goal, known, the selected stop and the view — so a route, a stop and
// a shortened map are each a link someone can send (M3P3.2).
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { ApiUnreachable } from "../api/client";
import { useAuthoring, useRoute } from "../api/queries";
import type { RouteOut } from "../api/schema";
import { shownTime } from "../common/format";
import { useRouteParams, withRoute } from "../common/url";
import { ErrorNotice } from "../layout/ErrorNotice";
import { MoreMenu } from "../layout/MoreMenu";
import { NoGoal } from "../layout/NoGoal";
import { TopBar } from "../layout/TopBar";
import { usePageTitle } from "../layout/title";
import { routeKey, routesOf, toOpen } from "../learner/routes";
import { readSitting } from "../learner/sitting";
import { useEvidence, useForgotten, useKnown } from "../learner/useEvidence";
import { RouteWords } from "../node/ConnectingWords";
import { skipHref } from "../placement/SkipKnown";
import { testable } from "../selftest/assemble";
import { Segmented } from "../ui/Segmented";
import { layout } from "./layout";
import { Outline, subjects } from "./Outline";
import { AlsoReady, WhatYouKnow } from "./Rail";
import { RouteMap } from "./RouteMap";
import { StopPanel } from "./StopPanel";
import { statesOf, upNext } from "./states";
import { goalNames, Tabs } from "./Tabs";
import { Finished, UpNext } from "./UpNext";

const NONE: string[] = [];
/** As many goals as the log keeps of one route. */
const MOST_GOALS = 10;
/** Narrower than this a map is mostly scrolling, so the list comes first. */
const NARROW = "(max-width: 639px)";

/** Writes the route into the learner's log as its page is opened (H4): once a visit, so two tabs
 * on two routes do not answer each other for ever. */
function useRemembered(goals: string[], drawn: boolean) {
  const { entries, append, ready } = useEvidence();
  const written = useRef("");
  useEffect(() => {
    if (!ready || !drawn || goals.length > MOST_GOALS) return;
    const [first] = goals;
    const key = routeKey(goals);
    if (first === undefined || written.current === key) return;
    written.current = key;
    const event = toOpen(goals, entries);
    if (event !== null) append(first, event);
  }, [append, entries, ready, goals, drawn]);
}

/** Topics the URL asks for that nobody has written yet. */
function Missing({ missing, goals }: { missing: string[]; goals: string[] }) {
  const authoring = useAuthoring();
  if (missing.length === 0) return null;
  return (
    <section
      aria-label="Not written yet"
      className="rounded-panel border border-border bg-surface p-4"
    >
      <h2 className="font-medium">Not written yet</h2>
      <p className="text-sm text-ink-2">
        You can continue with the available stops
        {authoring ? " and request the missing topics." : "."}
      </p>
      <ul>
        {missing.map((goal) => (
          <li key={goal}>
            {authoring ? (
              <Link className="text-sm text-sel" to={requestHref(goal, goals)}>
                Request {goal}
              </Link>
            ) : (
              <span className="text-sm">{goal}</span>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

const requestHref = (goal: string, goals: string[]) =>
  `/request?${new URLSearchParams([["goal", goal], ["node", goal], ...goals.map((id) => ["route_goal", id])])}`;

/** The legend: the marks the labels do not name. */
function Legend() {
  return (
    <p className="text-[12px] text-ink-2">
      Every line ends at your goal. Thin lines are extra needs. Stops at the same distance can be
      done in any order.
    </p>
  );
}

/** The self-test a route offers: the one left unfinished, or a new one when there are questions. */
function useTest(whole: RouteOut | undefined, urlKnown: string[]) {
  const { owner } = useEvidence();
  if (whole === undefined) return { offer: null, again: null };
  const href = withRoute("/test", whole.goals, urlKnown);
  const begun = readSitting(owner, whole.goals);
  const fresh = `${href}&new=1`;
  if (begun !== null && !begun.done) {
    return { offer: { name: "Continue your test", href }, again: fresh };
  }
  const any = testable(whole.stops).length > 0;
  return { offer: any ? { name: "Test yourself", href: fresh } : null, again: null };
}

/** What is done once with a route. One that is gone can still be removed. */
function Tools({
  goals,
  whole,
  left,
}: {
  goals: string[];
  whole: RouteOut | undefined;
  left: RouteOut | undefined;
}) {
  const navigate = useNavigate();
  const { known: urlKnown } = useRouteParams();
  const { entries, append } = useEvidence();
  const { again } = useTest(whole, urlKnown);
  const skip = left === undefined ? null : skipHref(left, urlKnown);
  const kept = routesOf(entries).some((route) => routeKey(route) === routeKey(goals));

  function remove() {
    append(goals[0] ?? "", { kind: "route", goals, open: false });
    // Back must not open it again.
    navigate("/", { replace: true });
  }

  const items = [
    ...(again === null ? [] : [{ name: "Start a new test", href: again }]),
    ...(skip === null ? [] : [{ name: "Skip what I know", href: skip }]),
    ...(kept ? [{ name: "Remove this route", onPick: remove }] : []),
  ];
  return items.length === 0 ? null : <MoreMenu items={items} />;
}

function TheRoute({ whole, left }: { whole: RouteOut; left: RouteOut }) {
  const [params, setParams] = useSearchParams();
  const { known: urlKnown } = useRouteParams();
  const known = new Set(useKnown(urlKnown));
  const { entries } = useEvidence();
  const [narrow] = useState(() => window.matchMedia?.(NARROW).matches ?? false);
  const view = params.get("view") ?? (narrow ? "list" : "map");

  const next = upNext(left, known, entries);
  const states = statesOf(whole, left, known, next?.id ?? null);
  const drawn = useMemo(() => layout(whole), [whole]);
  const bySubject = subjects(
    whole,
    drawn.lines.map((line) => line.region.id),
  );
  const chosen = whole.stops.find((stop) => stop.id === params.get("stop"));
  const minutes = left.stops
    .filter((stop) => !known.has(stop.id))
    .reduce((sum, stop) => sum + stop.minutes, 0);
  const name = goalNames(whole);
  const pageOf = (id: string) => withRoute(`/node/${id}`, whole.goals, urlKnown);

  const test = useTest(whole, urlKnown).offer;

  function put(name: string, value: string | null) {
    const changed = new URLSearchParams(params);
    if (value === null) changed.delete(name);
    else changed.set(name, value);
    setParams(changed);
  }

  return (
    <div className="grid items-start gap-[18px] lg:grid-cols-[minmax(0,1fr)_340px]">
      <div className="flex min-w-0 flex-col gap-[18px]">
        {next === null ? (
          <Finished name={name} test={test?.href ?? null} />
        ) : (
          <UpNext stop={next} href={pageOf(next.id)} />
        )}
        <section className="flex min-w-0 flex-col gap-3 elevated rounded-panel border border-border bg-surface px-[18px] py-4">
          <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
            <div className="flex min-w-0 flex-1 basis-72 flex-col gap-0.5">
              <h1 className="text-[17px] font-semibold">Your route to {name}</h1>
              {whole.stops
                .filter((stop) => whole.goals.includes(stop.id))
                .map((stop) => (
                  <p key={stop.id} className="max-w-[72ch] text-[13.5px] text-ink-2">
                    {stop.claim}
                  </p>
                ))}
            </div>
            <div className="flex items-center gap-3.5">
              {next !== null && (
                <span className="text-[13px] text-ink-2">{shownTime(minutes)} left</span>
              )}
              <Segmented
                label="View"
                value={view}
                onChange={(which) => put("view", which)}
                options={[
                  { key: "map", label: "Map" },
                  { key: "list", label: "List" },
                ]}
              />
            </div>
          </div>
          {view === "list" ? (
            <Outline subjects={bySubject} states={states} href={pageOf} />
          ) : (
            <>
              <RouteMap
                route={whole}
                states={states}
                selected={chosen?.id ?? null}
                onSelect={(id) => put("stop", id)}
              />
              <Legend />
            </>
          )}
        </section>
        <RouteWords goals={whole.goals} stops={left.stops.map((stop) => stop.id)} />
      </div>
      <div className="flex min-w-0 flex-col gap-4">
        {chosen !== undefined && view !== "list" && (
          <StopPanel route={whole} drawn={drawn} stop={chosen} onClose={() => put("stop", null)} />
        )}
        <AlsoReady
          stops={whole.stops.filter((stop) => states.get(stop.id) === "ready")}
          href={pageOf}
        />
        <WhatYouKnow subjects={bySubject} states={states} test={next === null ? null : test} />
      </div>
    </div>
  );
}

/** The goals of the URL, each once, the same array for as long as they are the same. */
function useGoals(written: string[]): string[] {
  const said = JSON.stringify([...new Set(written)]);
  return useMemo(() => JSON.parse(said), [said]);
}

export function RoutePage() {
  usePageTitle("Your route");
  const { goals: written, known: urlKnown } = useRouteParams();
  // The route is the goals asked for, whether or not all of them are written yet.
  const goals = useGoals(written);
  const authoring = useAuthoring();
  const { ready } = useEvidence();
  // Nothing is asked before the log is read, so a route is never drawn with nothing known on it.
  const asked = ready ? goals : NONE;
  const whole = useRoute(asked, NONE);
  const left = useRoute(asked, useKnown(urlKnown), useForgotten(urlKnown));
  useRemembered(goals, whole.data !== undefined);
  const error = whole.error ?? left.error;

  return (
    <div className="min-h-screen">
      <TopBar />
      <main className="mx-auto flex max-w-[1352px] flex-col gap-[18px] px-4 py-6 sm:px-9">
        {ready && goals.length > 0 && (
          <Tabs goals={goals} urlKnown={urlKnown}>
            <Tools goals={goals} whole={whole.data} left={left.data} />
          </Tabs>
        )}
        <Missing missing={whole.data?.missing_goals ?? NONE} goals={goals} />
        {goals.length === 0 ? (
          <NoGoal />
        ) : error !== null ? (
          <div className="flex flex-col gap-3">
            <ErrorNotice error={error} />
            {authoring &&
              error instanceof ApiUnreachable &&
              error.status === 404 &&
              goals.map((goal) => (
                <Link className="text-sel" key={goal} to={requestHref(goal, goals)}>
                  Request {goal} · not written yet
                </Link>
              ))}
          </div>
        ) : whole.data === undefined || left.data === undefined ? (
          <p className="text-[15px] text-ink-2">Weaving your route…</p>
        ) : (
          <TheRoute whole={whole.data} left={left.data} />
        )}
      </main>
    </div>
  );
}
