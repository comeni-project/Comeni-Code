// A reviewed route, and where its learner is on it (M8.9 spec, X1).
import { Link } from "react-router";
import { SECONDARY } from "../layout/buttons";
import { Bar } from "../route/Bar";
import { shownLevel, shownTime } from "../start/format";
import type { Standing } from "./rules";

export function TrackCard({
  name,
  href,
  begun,
  standing: { total, known, minutes, levels },
}: {
  name: string;
  href: string;
  begun: boolean;
  standing: Standing;
}) {
  const [lowest, highest] = levels.map(shownLevel);
  const span = lowest === highest ? lowest : `${lowest} → ${highest}`;
  const time = minutes === 0 ? "" : ` · ${shownTime(minutes)}${known > 0 ? " left" : ""}`;
  return (
    <li className="flex flex-col gap-3 elevated rounded-panel border border-border bg-surface px-5 py-[18px]">
      <div className="flex flex-1 flex-col gap-[3px]">
        <h3 className="text-[16.5px] font-semibold">{name}</h3>
        <p className="text-[13px] text-ink-2">{`${span}${time}`}</p>
      </div>
      <div className="flex items-center gap-3.5">
        <div className="flex min-w-0 flex-1 flex-col gap-1.5">
          <Bar done={known} total={total} />
          <span className="text-[12.5px] text-ink-3">
            {known === 0
              ? `${total} ${total === 1 ? "topic" : "topics"}`
              : known === total
                ? `You know all ${total}`
                : `You know ${known} of ${total}`}
          </span>
        </div>
        <Link
          to={href}
          aria-label={`${begun ? "Continue" : "Start"} ${name}`}
          className={SECONDARY}
        >
          {begun ? "Continue" : "Start"}
        </Link>
      </div>
    </li>
  );
}
