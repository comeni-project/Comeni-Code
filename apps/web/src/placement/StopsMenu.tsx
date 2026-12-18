// The route as it began, behind its stop count (M8.3 P6): what is known, what went with it, and
// what is being asked.
import { useEffect, useRef, useState } from "react";
import type { RouteOut } from "../api/schema";
import { shownStops } from "../start/format";

export function StopsMenu({
  began,
  route,
  known,
  asking,
}: {
  began: RouteOut;
  route: RouteOut;
  /** The topics shown known in this sitting. */
  known: ReadonlySet<string>;
  asking: string | null;
}) {
  const [open, setOpen] = useState(false);
  const menu = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!open) return;
    const outside = (event: Event) => {
      if (!menu.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    };
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const on = new Set(route.stops.map((stop) => stop.id));
  const state = (id: string) =>
    known.has(id) ? "known" : !on.has(id) ? "not needed" : id === asking ? "asking now" : null;
  return (
    <div ref={menu} className="relative">
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className={`inline-flex items-center gap-1.5 rounded-[9px] border bg-surface px-3 py-1.5 text-[13.5px] hover:border-sel ${
          open ? "border-sel" : "border-border"
        }`}
      >
        {shownStops(route.stops.length)}
        <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true">
          <path d="M3 4.5l3 3 3-3" className="fill-none stroke-current" strokeWidth={1.6} />
        </svg>
      </button>
      {open && (
        <ul
          aria-label="Stops"
          className="absolute top-full right-0 z-10 mt-2 flex max-h-[calc(100vh-76px)] w-[min(340px,calc(100vw-32px))] flex-col overflow-y-auto rounded-panel border border-border bg-surface py-2 shadow-[var(--float)]"
        >
          {began.stops.map((stop) => {
            const said = state(stop.id);
            const gone = said === "known" || said === "not needed";
            return (
              <li
                key={stop.id}
                className={`flex items-center gap-2.5 px-[18px] py-2 text-[13.5px] ${
                  gone ? "text-ink-3" : said ? "font-semibold text-sel" : ""
                }`}
              >
                <span className="min-w-0 flex-1">
                  <span className={gone ? "line-through" : ""}>{stop.title}</span>
                  {said && <span className="sr-only">, {said}</span>}
                </span>
                {said === "known" && (
                  <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden="true">
                    <path
                      d="M3 8.5l3 3 7-7"
                      className="fill-none stroke-ink-2"
                      strokeWidth={2}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
