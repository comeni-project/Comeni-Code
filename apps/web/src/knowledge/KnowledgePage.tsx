// What you know (L9; M8.8 spec, H3): every known topic by subject, with its last self-test.
import { Link } from "react-router";
import { useTopics } from "../api/queries";
import type { ResultOut } from "../api/schema";
import { ErrorNotice } from "../layout/ErrorNotice";
import { TopBar } from "../layout/TopBar";
import { usePageTitle } from "../layout/title";
import { lastTested } from "../learner/known";
import { useEvidence, useSynced } from "../learner/useEvidence";
import { ResultTag } from "../selftest/ResultTag";

/** By subject, the fullest first, each in alphabetical order. */
function bySubject(topics: ResultOut[]) {
  const subjects = new Map<string, { name: string; topics: ResultOut[] }>();
  for (const topic of [...topics].sort((a, b) => a.title.localeCompare(b.title))) {
    const held = subjects.get(topic.region.id) ?? { name: topic.region.name, topics: [] };
    held.topics.push(topic);
    subjects.set(topic.region.id, held);
  }
  return [...subjects.values()].sort(
    (a, b) => b.topics.length - a.topics.length || a.name.localeCompare(b.name),
  );
}

function Known({ ids }: { ids: string[] }) {
  const { entries } = useEvidence();
  const topics = useTopics(ids);
  const last = lastTested(entries);
  if (topics.isLoadingError) return <ErrorNotice error={topics.error} />;
  if (topics.data === undefined) return <p className="text-[15px] text-ink-2">Loading…</p>;
  return (
    <div className="gap-[18px] sm:columns-2 lg:columns-3">
      {bySubject(topics.data).map((subject) => (
        <section
          key={subject.name}
          aria-label={subject.name}
          className="mb-[18px] flex break-inside-avoid flex-col gap-2.5 elevated rounded-panel border border-border bg-surface px-5 pt-[18px] pb-2.5"
        >
          <div className="flex items-baseline justify-between gap-3">
            <h2 className="text-[15.5px] font-semibold">{subject.name}</h2>
            <span className="text-[12.5px] text-ink-3">{subject.topics.length}</span>
          </div>
          <ul>
            {subject.topics.map((topic) => {
              const result = last.get(topic.id)?.result;
              return (
                <li key={topic.id} className="border-t border-border">
                  <Link
                    to={`/node/${topic.id}`}
                    className="flex items-center gap-2.5 py-[9px] text-[14px] hover:text-sel"
                  >
                    <span className="min-w-0 flex-1">{topic.title}</span>{" "}
                    {(result === "solid" || result === "shaky") && <ResultTag result={result} />}
                  </Link>
                </li>
              );
            })}
          </ul>
        </section>
      ))}
    </div>
  );
}

export function KnowledgePage() {
  usePageTitle("What you know");
  const { known, ready } = useEvidence();
  const synced = useSynced();
  const ids = [...known].sort();
  // Those that still exist, as the cards show.
  const count = useTopics(ids).data?.length ?? 0;
  return (
    <div className="min-h-screen">
      <TopBar />
      <main className="mx-auto flex max-w-[1352px] flex-col gap-5 px-4 py-6 sm:px-9">
        <div className="flex flex-wrap items-baseline gap-x-3.5">
          <h1 className="text-[32px] font-semibold tracking-[-0.02em]">What you know</h1>
          {count > 0 && (
            <span className="text-[15px] text-ink-2">
              {count} {count === 1 ? "topic" : "topics"}
            </span>
          )}
        </div>
        {ids.length > 0 ? (
          <Known ids={ids} />
        ) : ready && synced ? (
          <p className="text-[15px] text-ink-2">
            Nothing yet.{" "}
            <Link to="/start" className="text-sel underline">
              Pick something to learn
            </Link>
          </p>
        ) : null}
      </main>
    </div>
  );
}
