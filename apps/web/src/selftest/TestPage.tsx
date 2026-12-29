// A self-test (L13, M8.7): choose what to cover, answer one question at a time with nothing said of
// how it goes, then see what each topic showed.
//
// The goals and the known topics are in the URL; `new` asks for a fresh test over one begun or
// finished. The test's place is kept in this browser, and what it shows goes in the evidence log.
import { type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { fresh } from "../api/problem";
import { usePools, useRoute } from "../api/queries";
import type { StopOut } from "../api/schema";
import { useRouteParams, withRoute } from "../common/url";
import { Ask } from "../exam/Ask";
import type { Answer } from "../exam/grade";
import { PRIMARY } from "../layout/buttons";
import { Failed } from "../layout/Failed";
import { FocusBar } from "../layout/FocusBar";
import { NoGoal } from "../layout/NoGoal";
import { usePageTitle } from "../layout/title";
import type { Event, Given } from "../learner/log";
import { type Answered, keepSitting, readSitting, type Sitting } from "../learner/sitting";
import { useEvidence } from "../learner/useEvidence";
import { picks, testable, topics } from "./assemble";
import { byTopic } from "./results";
import { TestResults } from "./TestResults";
import { TestStart } from "./TestStart";

const NONE: string[] = [];

/** Whether the test in storage is not the one this tab is at: another, or the same further on. */
const moved = (stored: Sitting, here: Sitting): boolean =>
  stored.seed !== here.seed ||
  stored.done !== here.done ||
  stored.answers.length > here.answers.length;

function Test({ goals, urlKnown }: { goals: string[]; urlKnown: string[] }) {
  const { entries, known: logged, append, owner } = useEvidence();
  const [params, setParams] = useSearchParams();
  const [held, setHeld] = useState(() => readSitting(owner, goals));
  const starting = params.has("new") || held === null;
  const sitting = starting ? null : held;

  // Everything on the way to the goals, known or not.
  const route = useRoute(goals, NONE);
  const pools = usePools(sitting?.topics ?? NONE, sitting?.seed ?? "0");

  const keep = useCallback(
    (next: Sitting) => {
      keepSitting(owner, goals, next);
      setHeld(next);
    },
    [owner, goals],
  );

  // A tab left open follows the one that is used.
  useEffect(() => {
    const follow = () => {
      const stored = readSitting(owner, goals);
      if (stored !== null) setHeld((here) => (here && moved(stored, here) ? stored : here));
    };
    window.addEventListener("storage", follow);
    return () => window.removeEventListener("storage", follow);
  }, [owner, goals]);

  // The questions are picked once the pools are here, then kept: the log grows as the test goes.
  const served = pools.data;
  const unpicked = sitting !== null && sitting.picks.length === 0;
  useEffect(() => {
    if (!unpicked || served === undefined || sitting === null) return;
    const made = picks(served, entries, sitting.length, sitting.seed);
    if (made.length > 0) keep({ ...sitting, picks: made });
  }, [unpicked, served, sitting, entries, keep]);

  const poolOf = (node: string) => served?.find((pool) => pool.node === node);
  const questionOf = (pick: { node: string; check: string }) =>
    poolOf(pick.node)?.questions.find((question) => question.id === pick.check);
  // Not answered yet, and still there: content may change while a test waits.
  const left = (sitting?.picks ?? []).filter(
    (pick) =>
      questionOf(pick) !== undefined &&
      !sitting?.answers.some((one) => one.node === pick.node && one.check === pick.check),
  );

  /** Record what each topic showed, once: the sitting is kept as done in the same step. */
  const finish = (ended: Sitting) => {
    for (const { node, result } of byTopic(ended.answers)) {
      append(node, { kind: "tested", result });
      if (result === "solid" && !logged.has(node))
        append(node, { kind: "known", source: "self-test" });
      // Said of one not known too: what is built on it may be, and would hide it (#549).
      if (result === "not-yet") append(node, { kind: "forgotten" });
    }
    keep({ ...ended, done: true });
  };

  // What was left of a waiting test is gone: it ends with what was answered.
  const ended = useRef(false);
  const stranded =
    sitting !== null &&
    !sitting.done &&
    served !== undefined &&
    sitting.picks.length > 0 &&
    left.length === 0;
  useEffect(() => {
    if (!stranded || ended.current || sitting === null) return;
    ended.current = true;
    finish(sitting);
  });

  function onAnswer(answer: Answer, event: Event, given: Given | null) {
    const [now] = left;
    if (now === undefined || sitting === null) return;
    // Another tab may have gone on with this test, or begun another: take its place, and say
    // nothing of an answer that is no longer asked for.
    const stored = readSitting(owner, goals);
    if (stored !== null && moved(stored, sitting)) {
      setHeld(stored);
      return;
    }
    append(now.node, event);
    const one: Answered = { ...now, right: answer === "right", given };
    const next = { ...sitting, answers: [...sitting.answers, one] };
    if (left.length === 1) {
      ended.current = true;
      finish(next);
    } else keep(next);
  }

  function start(stops: StopOut[], length: number) {
    const seed = fresh();
    ended.current = false;
    const covered = topics(stops, entries, length, seed);
    keep({
      v: 1,
      at: new Date().toISOString(),
      seed,
      length,
      topics: covered,
      picks: [],
      answers: [],
      done: false,
    });
    const now = new URLSearchParams(params);
    now.delete("new");
    setParams(now, { replace: true });
  }

  // A link that leaves never calls known what this test found was not.
  const notYet = sitting?.done
    ? byTopic(sitting.answers).flatMap((one) => (one.result === "not-yet" ? [one.node] : []))
    : [];
  const carried = urlKnown.filter((id) => !notYet.includes(id));
  const out = withRoute("/route", goals, carried);
  const titles = new Map(route.data?.stops.map((stop) => [stop.id, stop.title]));

  function body(): ReactNode {
    const missing = [route, pools].find((asking) => asking.isLoadingError);
    if (missing?.error)
      return <Failed error={missing.error} out={out} onRetry={() => void missing.refetch()} />;
    if (route.data === undefined) return null;
    const nothing =
      sitting === null
        ? testable(route.data.stops).length === 0
        : unpicked && served?.every((pool) => pool.questions.length === 0);
    if (nothing)
      return (
        <div className="flex flex-col gap-7">
          <h1 className="text-[24px] font-semibold">There is nothing to test on this route yet.</h1>
          <Link to={out} className={`${PRIMARY} self-start`}>
            Go to your route
          </Link>
        </div>
      );
    if (sitting === null)
      return (
        <TestStart
          stops={route.data.stops}
          known={new Set([...urlKnown, ...logged])}
          onStart={start}
        />
      );
    if (served === undefined) return null;
    if (sitting.done)
      return (
        <TestResults
          answers={sitting.answers}
          pools={served}
          titles={titles}
          out={out}
          again={`${withRoute("/test", goals, carried)}&new=1`}
          topicHref={(node) => withRoute(`/node/${node}`, goals, carried)}
        />
      );
    const [now] = left;
    const pool = now && poolOf(now.node);
    const question = now && questionOf(now);
    if (!now || !pool || !question) return null;
    return (
      <Ask
        key={`${sitting.seed}:${now.node}:${now.check}`}
        node={now.node}
        action="Next"
        question={question}
        pool={pool}
        onAnswer={onAnswer}
      />
    );
  }

  const title = route.data?.goals.map((goal) => titles.get(goal) ?? goal).join(", ");
  const share =
    sitting !== null && !sitting.done && sitting.picks.length > 0
      ? sitting.answers.length / (sitting.answers.length + left.length || 1)
      : null;
  return (
    <div className="flex min-h-screen flex-col">
      <FocusBar out={out} title={title ? `Learn ${title}` : ""} share={share} />
      <main className="flex flex-1 justify-center px-4 pt-10 pb-16 sm:pt-[72px]">
        <div className="w-full max-w-[640px]">{body()}</div>
      </main>
    </div>
  );
}

export function TestPage() {
  usePageTitle("Self-test");
  const { goals, known } = useRouteParams();
  const { ready, owner } = useEvidence();
  if (goals.length === 0)
    return (
      <main className="mx-auto max-w-[640px] px-4 pt-[72px]">
        <NoGoal />
      </main>
    );
  // Nothing before the log is read: what is known, and whose test it is, come from it.
  if (!ready) return null;
  return <Test key={`${owner}:${goals.join("\n")}`} goals={goals} urlKnown={known} />;
}
