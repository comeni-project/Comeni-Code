// Placement (L2, M8.3): a few questions, and the stops a learner knows leave their route. The word
// is ours; the page never says it.
//
// The goals, the known topics and the level are in the URL. What was answered in this sitting is
// the page's own; what it shows goes in the evidence log as it happens.
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { fresh } from "../api/problem";
import { useExam, useRoute } from "../api/queries";
import type { RouteOut } from "../api/schema";
import { Ask } from "../exam/Ask";
import { PRIMARY, SECONDARY } from "../layout/buttons";
import { ErrorNotice } from "../layout/ErrorNotice";
import type { Event } from "../learner/log";
import { useEvidence } from "../learner/useEvidence";
import { NoGoal } from "../route/NoGoal";
import { shownStops, shownTime } from "../start/format";
import { useRouteParams, withRoute } from "../url";
import { LevelChoice } from "./LevelChoice";
import { type Answer, askable, LEVELS, next, settled } from "./next";
import { StopsMenu } from "./StopsMenu";

function Bar({
  out,
  title,
  share,
  menu,
}: {
  out: string;
  title: string;
  /** How much of the route is settled, 0 to 1; null when no question is being asked. */
  share: number | null;
  menu?: ReactNode;
}) {
  return (
    <header className="grid h-[60px] shrink-0 grid-cols-[1fr_auto_1fr] items-center gap-4 border-b border-border bg-surface px-4 sm:px-6">
      <div className="flex min-w-0 items-center gap-3 text-[14px] text-ink-2">
        <Link
          to={out}
          aria-label="Close"
          className="flex size-[34px] shrink-0 items-center justify-center rounded-[9px] border border-border hover:border-sel"
        >
          <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
            <path
              d="M4 4l8 8M12 4l-8 8"
              className="stroke-current"
              strokeWidth={1.8}
              strokeLinecap="round"
            />
          </svg>
        </Link>
        <span className="truncate">{title}</span>
      </div>
      <div aria-hidden="true" className="w-[min(320px,24vw)]">
        {share !== null && (
          <div className="h-1.5 overflow-hidden rounded-pill bg-border-2">
            <div className="h-full bg-ink" style={{ width: `${share * 100}%` }} />
          </div>
        )}
      </div>
      <div className="flex justify-end">{menu}</div>
    </header>
  );
}

/** What takes a question's place takes its focus too, so it is heard and the keyboard is not lost. */
function useFocusHere<T extends HTMLElement>() {
  const here = useRef<T>(null);
  useEffect(() => here.current?.focus(), []);
  return here;
}

function Failed({ error, out, onRetry }: { error: Error; out: string; onRetry: () => void }) {
  const here = useFocusHere<HTMLDivElement>();
  return (
    <div className="flex flex-col gap-5">
      <div ref={here} role="alert" tabIndex={-1} className="outline-none">
        <ErrorNotice error={error} />
      </div>
      <div className="flex items-center gap-3">
        <button type="button" className={SECONDARY} onClick={onRetry}>
          Try again
        </button>
        <Link to={out} className={SECONDARY}>
          Go to your route
        </Link>
      </div>
    </div>
  );
}

function Finished({ route, skipped }: { route: RouteOut; skipped: number }) {
  const here = useFocusHere<HTMLHeadingElement>();
  return (
    <div className="flex flex-col gap-2">
      <h1
        ref={here}
        tabIndex={-1}
        className="text-[40px] font-semibold tracking-[-0.02em] outline-none"
      >
        {shownStops(route.stops.length)} to go
      </h1>
      <p className="text-[17px] text-ink-2">
        {skipped > 0 ? `${skipped} skipped · ` : ""}
        {shownTime(route.minutes)}
      </p>
    </div>
  );
}

const NOTHING: ReadonlyMap<string, readonly Answer[]> = new Map();

function Sitting({ goals, urlKnown }: { goals: string[]; urlKnown: string[] }) {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const { entries, known: logged, append, ready } = useEvidence();
  // One seed for the sitting, so a question is not redrawn while it is read (M8.6 spec, V4).
  const [seed] = useState(fresh);
  const [said, setSaid] = useState(NOTHING);
  const [asked, setAsked] = useState<ReadonlySet<string>>(new Set());
  const out = withRoute("/route", goals, urlKnown);
  const level = params.get("level") ?? "";

  const shown = new Set([...said].filter(([, all]) => settled(all) === "known").map(([id]) => id));
  // What is known now, this sitting's included at once, so a route that still holds a topic just
  // shown known is never asked from. Nothing is asked before the log is read.
  const extra = [...new Set([...logged, ...shown])].filter((id) => !urlKnown.includes(id)).sort();
  const query = useRoute(ready ? goals : [], [...urlKnown, ...extra]);
  const route = query.data;

  // The route as it began, until the first answer; then the last one seen, while a new one comes.
  const [began, setBegan] = useState<RouteOut | null>(null);
  const [last, setLast] = useState<RouteOut | null>(null);
  if (route && route !== last) {
    setLast(route);
    if (said.size === 0) setBegan(route);
  }

  const chosen = LEVELS.includes(level);
  const stop = route && chosen ? next(route, said, level) : null;
  const pool = useExam(stop?.id ?? null, seed);
  // The topic asked next if this one is kept, fetched while this one is read.
  const ahead =
    stop && route ? next(route, new Map([...said, [stop.id, ["unsure"] as const]]), level) : null;
  useExam(ahead?.id ?? null, seed);

  const add = useCallback(
    (id: string, answer: Answer) =>
      setSaid((old) => new Map([...old, [id, [...(old.get(id) ?? []), answer]]])),
    [],
  );
  const stopId = stop?.id;
  const onNone = useCallback(() => {
    if (stopId !== undefined) add(stopId, "unsure");
  }, [add, stopId]);

  function onAnswer(check: string, answer: Answer, event: Event) {
    if (!stop) return;
    append(stop.id, event);
    if (settled([...(said.get(stop.id) ?? []), answer]) === "known")
      append(stop.id, { kind: "known", source: "placement" });
    setAsked(new Set([...asked, check]));
    add(stop.id, answer);
  }

  const goal = (
    <Link to={out} className={`${PRIMARY} self-start`}>
      Go to your route
    </Link>
  );
  // A refresh that fails behind a question leaves what there is; only a missing answer is a failure.
  const missing = [query, ...(stop ? [pool] : [])].find((asking) => asking.isLoadingError);

  function body(): ReactNode {
    if (missing?.error)
      return <Failed error={missing.error} out={out} onRetry={() => void missing.refetch()} />;
    if (!route || !began) return null;
    if (said.size === 0 && askable(route, said).length === 0)
      return (
        <div className="flex flex-col gap-7">
          <h1 className="text-[24px] font-semibold">There is nothing to skip on this route yet.</h1>
          {goal}
        </div>
      );
    if (!chosen)
      return (
        <LevelChoice
          route={route}
          onChoose={(to) => {
            if (to === null) {
              navigate(out);
              return;
            }
            const now = new URLSearchParams(params);
            now.set("level", to);
            setParams(now);
          }}
        />
      );
    if (stop)
      return pool.data ? (
        <Ask
          key={`${stop.id}:${said.get(stop.id)?.length ?? 0}`}
          stop={stop}
          pool={pool.data}
          asked={asked}
          entries={entries}
          onAnswer={onAnswer}
          onNone={onNone}
        />
      ) : null;
    return (
      <div className="flex flex-col gap-7">
        <Finished route={route} skipped={began.stops.length - route.stops.length} />
        {goal}
      </div>
    );
  }

  const title = last?.stops
    .filter((one) => last.goals.includes(one.id))
    .map((one) => one.title)
    .join(", ");
  const total = began ? askable(began, NOTHING).length : 0;
  const share = chosen && route && stop ? 1 - askable(route, said).length / total : null;
  return (
    <div className="flex min-h-screen flex-col">
      <Bar
        out={out}
        title={title ? `Learn ${title}` : ""}
        share={share}
        menu={
          began && last ? (
            <StopsMenu began={began} route={last} known={shown} asking={stop?.id ?? null} />
          ) : null
        }
      />
      <p role="status" className="sr-only">
        {said.size > 0 && last ? `${shownStops(last.stops.length)} left` : ""}
      </p>
      <main className="flex flex-1 justify-center px-4 pt-10 pb-16 sm:pt-[72px]">
        <div className="w-full max-w-[640px]">{body()}</div>
      </main>
    </div>
  );
}

export function PlacementPage() {
  const { goals, known } = useRouteParams();
  if (goals.length === 0)
    return (
      <main className="mx-auto max-w-[640px] px-4 pt-[72px]">
        <NoGoal />
      </main>
    );
  return <Sitting key={goals.join("\n")} goals={goals} urlKnown={known} />;
}
