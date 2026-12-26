// One topic in Explore's list, opened where it is (M8.9 spec, X3).
import { Link } from "react-router";
import type { ExploreTopicOut } from "../api/schema";
import { shownLevel } from "../common/format";
import { PRIMARY, SECONDARY } from "../layout/buttons";
import { StateMark } from "../route/Outline";

function Names({
  label,
  topics,
  onPick,
}: {
  label: string;
  topics: ExploreTopicOut[];
  onPick: (id: string) => void;
}) {
  if (topics.length === 0) return null;
  return (
    <>
      <dt className="text-ink-3">{label}</dt>
      <dd className="flex flex-wrap gap-x-2.5 gap-y-0.5">
        {topics.map((topic) => (
          <button
            key={topic.id}
            type="button"
            onClick={() => onPick(topic.id)}
            className="text-left text-sel hover:underline"
          >
            {topic.title}
          </button>
        ))}
      </dd>
    </>
  );
}

export const rowId = (id: string) => `topic-${id}`;

export function Topic({
  topic,
  known,
  open,
  showLevel,
  needs,
  leadsTo,
  onToggle,
  onPick,
}: {
  topic: ExploreTopicOut;
  known: boolean;
  open: boolean;
  showLevel: boolean;
  needs: ExploreTopicOut[];
  leadsTo: ExploreTopicOut[];
  onToggle: () => void;
  onPick: (id: string) => void;
}) {
  return (
    <li
      className={`scroll-my-6 rounded-[10px] border-[1.5px] ${open ? "border-sel bg-sel-soft" : "border-transparent"}`}
    >
      <button
        id={rowId(topic.id)}
        type="button"
        aria-expanded={open}
        onClick={onToggle}
        className={`flex w-full items-center gap-[11px] rounded-[9px] px-3 py-2 text-left ${open ? "" : "hover:bg-bg"}`}
      >
        <StateMark state={known ? "known" : "behind"} />
        <span className={`min-w-0 flex-1 text-[14px] font-medium ${known ? "text-ink-2" : ""}`}>
          {topic.title}
          {known && <span className="sr-only">, known</span>}
        </span>{" "}
        <span className="shrink-0 text-[12px] text-ink-3">
          {showLevel ? `${shownLevel(topic.level)} · ` : ""}
          {topic.minutes} min
        </span>
      </button>
      {open && (
        <fieldset
          aria-label={topic.title}
          className="flex min-w-0 flex-col gap-3 pr-3.5 pb-4 pl-[43px]"
        >
          <p className="text-[13.5px] leading-normal text-ink-2">{topic.claim}</p>
          {needs.length + leadsTo.length > 0 && (
            <dl className="grid grid-cols-[auto_1fr] gap-x-3.5 gap-y-1.5 text-[13px]">
              <Names label="Needs" topics={needs} onPick={onPick} />
              <Names label="Leads to" topics={leadsTo} onPick={onPick} />
            </dl>
          )}
          <div className="flex flex-wrap items-center gap-2.5">
            <Link to={`/route?${new URLSearchParams({ goal: topic.id })}`} className={PRIMARY}>
              Build my route
            </Link>
            <Link to={`/node/${topic.id}`} className={SECONDARY}>
              Open page
            </Link>
          </div>
        </fieldset>
      )}
    </li>
  );
}
