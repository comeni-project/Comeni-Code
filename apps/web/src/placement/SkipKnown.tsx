// The way into placement (M8.3 P6), from Start and from the route; nothing when no stop can be
// asked about.
import { Link } from "react-router";
import type { RouteOut } from "../api/schema";
import { withRoute } from "../common/url";
import { askable } from "./next";

/** Where placement on this route starts; null when no stop can be asked about. */
export const skipHref = (route: RouteOut, known: readonly string[] = []): string | null =>
  askable(route, new Map()).length === 0 ? null : withRoute("/placement", route.goals, known);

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
  const href = skipHref(route, known);
  if (href === null) return null;
  return (
    <Link to={href} className={className}>
      Skip what I know
    </Link>
  );
}
