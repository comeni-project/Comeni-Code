// /studio opens the page a role starts from (pages.ts).
import { Navigate } from "react-router";
import { useAuthoring, useMe } from "../api/queries";
import { homeFor } from "./pages";
import { WrittenElsewhere } from "./WrittenElsewhere";

export function StudioHome() {
  const first = homeFor(useMe().data?.user?.role ?? "", useAuthoring());
  return first === undefined ? <WrittenElsewhere /> : <Navigate to={first.path} replace />;
}
