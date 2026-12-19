// The bar of a page that asks for one thing at a time (W6.1): a way out, whose route it is, and how
// far along. Placement and the self-test have it in place of the top bar.
import type { ReactNode } from "react";
import { Link } from "react-router";

export function FocusBar({
  out,
  title,
  share,
  menu,
}: {
  out: string;
  title: string;
  /** How much is done, 0 to 1; null when no question is being asked. */
  share: number | null;
  menu?: ReactNode;
}) {
  return (
    <header className="grid h-[60px] shrink-0 grid-cols-[1fr_auto_auto] items-center gap-4 border-b border-border bg-surface px-4 sm:grid-cols-[1fr_auto_1fr] sm:px-6">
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
      <div
        aria-hidden="true"
        className={`w-[min(320px,24vw)] ${share === null ? "max-sm:hidden" : ""}`}
      >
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
