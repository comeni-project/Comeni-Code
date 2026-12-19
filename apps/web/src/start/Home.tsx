// `/` (M8.8 spec, H1): the route last opened, at its own address; Start for someone with none.
import { useState } from "react";
import { Navigate, useLocation } from "react-router";
import { ApiUnreachable } from "../api/client";
import { useRoute } from "../api/queries";
import { TopBar } from "../layout/TopBar";
import { routesOf } from "../learner/routes";
import { useEvidence, useForgotten, useKnown, useSynced } from "../learner/useEvidence";
import { withRoute } from "../url";
import { StartPage } from "./StartPage";

const NONE: string[] = [];

/** The first of `routes` the index still has; the page it leads to asks the same question. */
function Latest({ routes }: { routes: string[][] }) {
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
  const { search } = useLocation();
  const { entries, ready } = useEvidence();
  const synced = useSynced();
  // A search or a shared goal is Start's.
  if (search !== "") return <Navigate replace to={`/start${search}`} />;
  // Until this browser has the account's log, it cannot say which route was last.
  if (!ready || !synced) return <TopBar />;
  return <Latest routes={routesOf(entries)} />;
}
