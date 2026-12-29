// Explore (L12; M8.9 spec): what there is to learn, as reviewed tracks and as topics by subject,
// narrowed by one search and one level. All of it is in the URL, and none of it touches a route.

import { type RefObject, useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useExplore } from "../api/queries";
import type { ExploreOut, ExploreTopicOut } from "../api/schema";
import { LEVELS } from "../api/vocabulary";
import { shownLevel } from "../common/format";
import { rankOf } from "../common/levels";
import { withRoute } from "../common/url";
import { ErrorNotice } from "../layout/ErrorNotice";
import { Glass, TopBar, useSlashFocuses } from "../layout/TopBar";
import { usePageTitle } from "../layout/title";
import { routeKey, routesOf } from "../learner/routes";
import { useEvidence, useForgotten } from "../learner/useEvidence";
import { Field, TextInput } from "../ui/Field";
import {
  Catalogue,
  columns,
  levelCounts,
  narrowTopics,
  narrowTracks,
  type Standing,
  standing,
} from "./rules";
import { rowId, Topic } from "./Topic";
import { TrackCard } from "./TrackCard";

const NONE: string[] = [];
/** How many tracks show before the rest are asked for. */
const TRACKS = 6;

/** The filters as the URL has them: a level that does not exist is none. */
function useFilters() {
  const [params, setParams] = useSearchParams();
  const level = params.get("level");
  return {
    words: params.get("q") ?? "",
    level: level !== null && rankOf(level) !== -1 ? level : null,
    picked: params.get("topic"),
    put: (changes: Record<string, string | null>) =>
      setParams(
        (held) => {
          const next = new URLSearchParams(held);
          for (const [name, value] of Object.entries(changes)) {
            if (value === null || value === "") next.delete(name);
            else next.set(name, value);
          }
          return next;
        },
        { replace: true },
      ),
  };
}
type Filters = ReturnType<typeof useFilters>;

function Level({
  name,
  count,
  on,
  onPick,
}: {
  name: string;
  /** None when only tracks are found: a zero beside one would say it is not there. */
  count: number | null;
  on: boolean;
  onPick: () => void;
}) {
  return (
    <button
      type="button"
      // own control: the level filter's cards, each with its count
      aria-pressed={on}
      onClick={onPick}
      className={`flex h-[38px] shrink-0 items-center gap-[7px] rounded-pill border px-3.5 text-[13.5px] ${
        on
          ? "border-sel bg-sel-soft font-semibold text-sel"
          : "border-border-2 bg-surface text-ink-2 hover:border-sel"
      }`}
    >
      {name} {count !== null && <span className="text-[12px]">{count}</span>}
    </button>
  );
}

function Heading({ name, count }: { name: string; count: number }) {
  return (
    <h2 className="text-[19px] font-semibold">
      {name} <span className="ml-1 text-[13.5px] font-normal text-ink-3">{count}</span>
    </h2>
  );
}

function Tracks({
  all,
  tracks,
  shown,
}: {
  all: Catalogue;
  /** Every track: what is done of each does not change with what is typed. */
  tracks: ExploreOut["tracks"];
  /** The tracks the words and the level leave. */
  shown: ExploreOut["tracks"];
}) {
  const { entries, known, ready } = useEvidence();
  const forgottenIds = useForgotten(NONE);
  const [every, setEvery] = useState(false);
  const begun = new Set(routesOf(entries).map(routeKey));
  const standings = useMemo(() => {
    const forgotten = new Set(forgottenIds);
    return new Map(tracks.map((track) => [track, standing(track, all, known, forgotten)]));
  }, [tracks, all, known, forgottenIds]);
  const found = shown
    .map((track) => ({ track, at: standings.get(track) as Standing }))
    .sort(
      (a, b) =>
        b.at.done / b.at.total - a.at.done / a.at.total || a.track.name.localeCompare(b.track.name),
    );
  // Their order is what is done, so they wait for the log and do not move under a pointer.
  if (found.length === 0 || !ready) return null;
  return (
    <section className="flex flex-col gap-3.5">
      <Heading name="Tracks" count={found.length} />
      <ul aria-label="Tracks" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {(every ? found : found.slice(0, TRACKS)).map(({ track, at }) => (
          <TrackCard
            key={track.public_id}
            name={track.name}
            href={withRoute("/route", track.goals, NONE)}
            begun={begun.has(routeKey(track.goals))}
            standing={at}
          />
        ))}
      </ul>
      {!every && found.length > TRACKS && (
        <button
          type="button"
          onClick={() => setEvery(true)}
          className="self-start text-[13.5px] font-medium text-sel hover:underline"
        >
          All {found.length} tracks
        </button>
      )}
    </section>
  );
}

function Topics({
  all,
  found,
  filters,
  goTo,
}: {
  all: Catalogue;
  found: ExploreTopicOut[];
  filters: Filters;
  goTo: GoTo;
}) {
  const { known } = useEvidence();
  const { picked, level, put } = filters;

  // The topic a link leads to comes into view whole, and the keyboard with it.
  useEffect(() => {
    if (picked === null || goTo.current !== picked) return;
    goTo.current = null;
    const row = document.getElementById(rowId(picked));
    row?.focus({ preventScroll: true });
    row?.closest("li")?.scrollIntoView?.({ block: "nearest" });
  }, [goTo, picked]);

  function follow(id: string) {
    goTo.current = id;
    const shown = found.some((topic) => topic.id === id);
    put({ topic: id, ...(shown ? {} : { q: null, level: null }) });
  }

  return (
    <section className="flex flex-col gap-3.5">
      <Heading name="Topics" count={found.length} />
      <div className="grid items-start gap-4 lg:grid-cols-3">
        {columns(found).map((column, at) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: there are always the same three columns
          <div key={at} className="flex min-w-0 flex-col gap-4 empty:hidden">
            {column.map((subject) => (
              <section
                key={subject.id}
                aria-label={subject.name}
                className="flex flex-col gap-1.5 elevated rounded-panel border border-border bg-surface px-2 pt-[15px] pb-2.5"
              >
                <div className="flex items-baseline justify-between gap-3 px-3">
                  <h3 className="text-[15px] font-semibold">{subject.name}</h3>
                  <span className="text-[12.5px] text-ink-3">{subject.topics.length}</span>
                </div>
                <ul className="flex flex-col">
                  {subject.topics.map((topic) => (
                    <Topic
                      key={topic.id}
                      topic={topic}
                      known={known.has(topic.id)}
                      open={topic.id === picked}
                      showLevel={level === null}
                      needs={topic.id === picked ? all.needs(topic.id) : NO_TOPICS}
                      leadsTo={topic.id === picked ? all.leadsTo(topic.id) : NO_TOPICS}
                      onToggle={() => put({ topic: topic.id === picked ? null : topic.id })}
                      onPick={follow}
                    />
                  ))}
                </ul>
              </section>
            ))}
          </div>
        ))}
      </div>
    </section>
  );
}

/** The topic to go to once it is drawn: one the URL names on arriving, or one a link leads to. */
type GoTo = RefObject<string | null>;
const NO_TOPICS: ExploreTopicOut[] = [];

function Found({ all, filters, goTo }: { all: ExploreOut; filters: Filters; goTo: GoTo }) {
  const { words, level, put } = filters;
  const catalogue = useMemo(() => new Catalogue(all.topics), [all.topics]);
  // The words narrow once, as they change: the counts and the level's topics come from that, and
  // nothing is narrowed again as the page redraws (the second audit).
  const matching = useMemo(() => narrowTopics(all.topics, words, null), [all.topics, words]);
  const counts = useMemo(() => levelCounts(matching, ""), [matching]);
  const topics = useMemo(
    () => (level === null ? matching : narrowTopics(matching, "", level)),
    [matching, level],
  );
  const shown = useMemo(
    () => narrowTracks(all.tracks, catalogue, words, level),
    [all.tracks, catalogue, words, level],
  );
  // Asked only with a level picked: whether another level has a track to offer.
  const anyTrack = useMemo(
    () => level !== null && narrowTracks(all.tracks, catalogue, words, null).length > 0,
    [all.tracks, catalogue, words, level],
  );
  const total = counts.reduce((sum, count) => sum + count, 0);
  const none = topics.length + shown.length === 0;
  const elsewhere = level !== null && (total > 0 || anyTrack);
  const counted = (count: number) => (total === 0 ? null : count);
  return (
    <>
      <fieldset
        aria-label="Level"
        className="-mx-4 flex min-w-0 gap-2 overflow-x-auto px-4 sm:mx-0 sm:px-0"
      >
        <Level
          name="All levels"
          count={counted(total)}
          on={level === null}
          onPick={() => put({ level: null })}
        />
        {LEVELS.map((one, at) => (
          <Level
            key={one}
            name={shownLevel(one)}
            count={counted(counts[at] ?? 0)}
            on={level === one}
            onPick={() => put({ level: one })}
          />
        ))}
      </fieldset>
      <p role="status" className="sr-only">
        {`${shown.length} ${shown.length === 1 ? "track" : "tracks"}, ${topics.length} ${topics.length === 1 ? "topic" : "topics"}`}
      </p>
      {none && elsewhere ? (
        <p className="text-[15px] text-ink-2">
          Nothing at this level{words.trim() === "" ? "" : ` for “${words.trim()}”`}.{" "}
          <button type="button" onClick={() => put({ level: null })} className="text-sel underline">
            Look at every level
          </button>
        </p>
      ) : none ? (
        <p className="text-[15px] text-ink-2">
          Nothing here{words.trim() === "" ? " yet" : ` for “${words.trim()}”`}.{" "}
          {words.trim() !== "" && (
            <Link
              to={`/start?${new URLSearchParams({ q: words.trim() })}`}
              className="text-sel underline"
            >
              Build a route for it instead
            </Link>
          )}
        </p>
      ) : (
        <>
          <Tracks all={catalogue} tracks={all.tracks} shown={shown} />
          {topics.length > 0 && (
            <Topics all={catalogue} found={topics} filters={filters} goTo={goTo} />
          )}
        </>
      )}
    </>
  );
}

export function ExplorePage() {
  usePageTitle("Explore");
  const explore = useExplore();
  const filters = useFilters();
  const goTo = useRef(filters.picked);
  const field = useRef<HTMLInputElement>(null);
  useSlashFocuses(field);
  // The field keeps its own words, so that typing never waits on the URL.
  const [typed, setTyped] = useState(filters.words);
  const [seen, setSeen] = useState(filters.words);
  if (filters.words !== seen) {
    setSeen(filters.words);
    setTyped(filters.words);
  }
  return (
    <div className="min-h-screen">
      <TopBar search={false} />
      <main className="mx-auto flex max-w-[1352px] flex-col gap-5 px-4 py-6 sm:px-9">
        <div className="flex flex-wrap items-center gap-x-[22px] gap-y-3">
          <h1 className="text-[32px] font-semibold tracking-[-0.02em]">Explore</h1>
          <search className="flex min-w-0 flex-1 basis-72">
            <Field
              label="Find a track or a topic"
              labelClassName="sr-only"
              className="flex h-11 min-w-0 flex-1 items-center gap-2.5 rounded-control border-[1.5px] border-border-2 bg-surface px-4 text-ink-3 focus-within:border-sel"
            >
              <Glass />
              <TextInput
                ref={field}
                type="search"
                value={typed}
                placeholder="Find a track or a topic"
                onChange={(event) => {
                  goTo.current = null; // typing keeps the keyboard
                  setTyped(event.target.value);
                  filters.put({ q: event.target.value });
                }}
                className="w-full bg-transparent text-[15px] text-ink outline-none placeholder:text-ink-3"
              />
            </Field>
          </search>
        </div>
        {explore.isPending ? (
          <p className="text-[15px] text-ink-2">Loading…</p>
        ) : explore.isLoadingError ? (
          <ErrorNotice error={explore.error} />
        ) : (
          <Found all={explore.data} filters={filters} goTo={goTo} />
        )}
      </main>
    </div>
  );
}
