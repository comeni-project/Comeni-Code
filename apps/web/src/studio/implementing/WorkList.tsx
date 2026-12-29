// Accepted requests by stage (S8): each to choose for assignment, open as its draft, or start.
import { Link } from "react-router";
import type { WorkItemOut } from "../../api/schema";
import { STAGES } from "../../api/vocabulary";
import { SECONDARY } from "../../layout/buttons";

/** At most this many are chosen at once: what one assignment takes. */
const MOST = 50;

export function WorkList({
  rows,
  selected,
  busy,
  onSelect,
  onStart,
}: {
  rows: readonly WorkItemOut[];
  selected: readonly string[];
  busy: boolean;
  onSelect: (identity: string, chosen: boolean) => void;
  onStart: (row: WorkItemOut) => void;
}) {
  return (
    <>
      {STAGES.map((stage) => {
        const group = rows.filter((row) => row.stage === stage);
        return group.length === 0 ? null : (
          <details key={stage} open className="rounded-panel border border-border bg-surface p-4">
            <summary className="font-medium">
              {stage} · {group.length}
            </summary>
            <ul>
              {group.map((row) => (
                <li
                  key={row.public_id}
                  className="flex flex-wrap items-center gap-3 border-b border-border py-3 text-sm"
                >
                  <input
                    type="checkbox"
                    aria-label={`Select ${row.title}`}
                    checked={selected.includes(row.public_id)}
                    disabled={
                      busy || (selected.length >= MOST && !selected.includes(row.public_id))
                    }
                    onChange={(event) => onSelect(row.public_id, event.target.checked)}
                  />
                  <span className="min-w-40 flex-1 font-medium">{row.title}</span>
                  <span>
                    {row.asked} asked · {row.routes_blocked ?? 0} routes blocked
                  </span>
                  <span>{row.assignee}</span>
                  <span className="text-xs text-ink-3">Review: {row.reviewer ?? "Unassigned"}</span>
                  {row.stalled && <span className="text-open">Stalled · 14 days</span>}
                  {row.draft_id && row.stage !== "discarded" ? (
                    <Link className="text-sel" to={`/studio/drafts/${row.draft_id}`}>
                      Open draft
                    </Link>
                  ) : (
                    <button type="button" className={SECONDARY} onClick={() => onStart(row)}>
                      Start writing
                    </button>
                  )}
                </li>
              ))}
            </ul>
          </details>
        );
      })}
    </>
  );
}
