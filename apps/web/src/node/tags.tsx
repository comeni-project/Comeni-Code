// The board's tags (L5): a grey one for a kind, and the level tag with its bars. A level describes
// a node's content, never the learner, so it spends no colour (tutor spec T10.1).

import { shownLevel } from "../common/format";
import { rankOf } from "../common/levels";

const TAG =
  "inline-flex items-center gap-1.5 self-start whitespace-nowrap rounded-pill border border-border-2 px-[9px] py-0.5 text-[11.5px] font-medium text-ink-2";

export function Tag({ children }: { children: string }) {
  return <span className={TAG}>{children}</span>;
}

/** One bar more at each level, from none at *First steps* to all four at *Advanced* (#558). */
export function LevelTag({ level }: { level: string }) {
  const filled = rankOf(level);
  return (
    <span className={TAG}>
      <svg width="12" height="10" viewBox="0 0 12 10" aria-hidden="true" className="fill-current">
        {[0, 1, 2, 3].map((bar) => (
          <rect
            key={bar}
            x={bar * 3.2}
            y={6 - bar * 2}
            width="2.4"
            height={4 + bar * 2}
            rx="0.6"
            opacity={bar < filled ? undefined : 0.35}
          />
        ))}
      </svg>
      {shownLevel(level)}
    </span>
  );
}
