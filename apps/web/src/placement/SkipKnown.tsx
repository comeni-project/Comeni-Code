// The way into placement (M8.3 P6), from Start and from the route; nothing when no stop can be
// asked about.
import type { RouteOut } from "../api/schema";
import { withRoute } from "../url";
import { askable } from "./next";

export function SkipKnown({
  route,
  known = [],
  className,
}: {
  route: RouteOut;
  /** The URL's own known topics: a link never carries the log's (M8.2 D2). */
  known?: readonly string[];
  className: string;
}) {
  if (askable(route, new Map()).length === 0) return null;
  return (
    <a href={withRoute("/placement", route.goals, known)} className={className}>
      Skip what I know
    </a>
  );
}
