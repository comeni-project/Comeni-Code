// The queue's page of requests (S7): each to choose, or open; and the pages either side.
import type { ContentRequestOut } from "../../api/schema";
import { SECONDARY } from "../../layout/buttons";

/** Requests a page holds, as the queue sends them. */
const PAGE = 100;
/** At most this many are chosen at once: what one decision takes. */
const MOST = 50;

export function RequestTable({
  rows,
  shown,
  selected,
  busy,
  offset,
  onSelect,
  onOpen,
  onPage,
}: {
  rows: readonly ContentRequestOut[];
  /** The page has its answer (not loading, not refused), so an empty one says so. */
  shown: boolean;
  selected: readonly string[];
  busy: boolean;
  offset: number;
  onSelect: (identity: string, chosen: boolean) => void;
  onOpen: (identity: string) => void;
  onPage: (offset: number) => void;
}) {
  return (
    <section className="overflow-auto rounded-panel border border-border bg-surface">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-border text-ink-3">
            <th className="p-3">Select</th>
            <th>Request</th>
            <th>Asked</th>
            <th>Routes blocked</th>
            <th>Waiting since</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.public_id} className="border-b border-border">
              <td className="p-3">
                <input
                  type="checkbox"
                  aria-label={`Select ${row.title}`}
                  checked={selected.includes(row.public_id)}
                  disabled={busy || (selected.length >= MOST && !selected.includes(row.public_id))}
                  onChange={(event) => onSelect(row.public_id, event.target.checked)}
                />
              </td>
              <td>
                <button
                  type="button"
                  className="py-3 font-medium text-sel"
                  onClick={() => onOpen(row.public_id)}
                >
                  {row.title}
                </button>
                <p className="text-xs text-ink-3">
                  {row.request_type} · {row.region || "No region"}
                </p>
              </td>
              <td>{row.asked}</td>
              <td>{row.blocked_routes?.length ?? 0}</td>
              <td>{new Date(row.created_at).toLocaleDateString()}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {shown && rows.length === 0 && <p className="p-5 text-ink-2">No requests in this view.</p>}
      <div className="flex gap-3 p-3">
        <button
          type="button"
          className={SECONDARY}
          disabled={offset === 0}
          onClick={() => onPage(Math.max(0, offset - PAGE))}
        >
          Previous
        </button>
        <button
          type="button"
          className={SECONDARY}
          disabled={rows.length < PAGE}
          onClick={() => onPage(offset + PAGE)}
        >
          Next
        </button>
      </div>
    </section>
  );
}
