// `/` (M8.8 spec, H1): the route last opened, at its own address; Start for someone with none.
import { useEffect, useState } from "react";
import { Navigate, useLocation } from "react-router";
import { ApiUnreachable } from "../api/client";
import { useRoute } from "../api/queries";
import { withRoute } from "../common/url";
import { TopBar } from "../layout/TopBar";
import { usePageTitle } from "../layout/title";
import { routesOf } from "../learner/routes";
import { useEvidence, useForgotten, useKnown, useSynced } from "../learner/useEvidence";
import { StartPage } from "./StartPage";

const NONE: string[] = [];

/** How long an account's log is waited for before going on with what this browser holds. */
const WAIT_MS = 3000;

/** The first of the routes the index still has; the page it leads to asks the same question.
 * The routes are read once: what arrives later never moves someone who is already on Start. */
function Latest({ opened }: { opened: string[][] }) {
  const [routes] = useState(opened);
  const [at, setAt] = useState(0);
  const goals = routes[at];
  const route = useRoute(goals ?? NONE, useKnown(NONE), useForgotten(NONE));
  if (goals === undefined) return <StartPage />;
  if (route.error instanceof ApiUnreachable && route.error.status === 404) {
    setAt(at + 1);
    return null;
  }
  // Any other failure is the Route page's to say.
  return route.isPending ? <TopBar /> : <Navigate replace to={withRoute("/route", goals, [])} />;
}

export function Home() {
  usePageTitle(null);
  const { search } = useLocation();
  const { entries, ready } = useEvidence();
  const synced = useSynced();
  // Once settled it stays so: a failed /api/me is asked again by whatever mounts, and unsettling
  // for that would mount and ask without end.
  const [settled, setSettled] = useState(false);
  if (!settled && ready && synced) setSettled(true);
  useEffect(() => {
    const late = setTimeout(() => setSettled(true), WAIT_MS);
    return () => clearTimeout(late);
  }, []);
  // A search or a shared goal is Start's.
  if (search !== "") return <Navigate replace to={`/start${search}`} />;
  // Until this browser has the account's log, it cannot say which route was last.
  if (!settled) return <TopBar />;
  return <Latest opened={routesOf(entries)} />;
}
