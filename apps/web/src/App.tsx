// The paths the app answers (M3 part 3 spec, M3P3.2). Part 4 adds /route, part 5 /node/:id.
import { lazy, Suspense } from "react";
import { Link, Navigate, Route, Routes, useLocation } from "react-router";
import { AccountPage } from "./account/AccountPage";
import { PrivacyPage } from "./account/PrivacyPage";
import { ForgotPasswordPage, SetPasswordPage } from "./account/SetPassword";
import { SignInErrorPage } from "./account/SignInErrorPage";
import { SignInPage } from "./account/SignInPage";
import { SignUpPage } from "./account/SignUpPage";
import { useClosed } from "./api/queries";
import { ExplorePage } from "./explore/ExplorePage";
import { HealthPage } from "./health/HealthPage";
import { Specimen } from "./identity/Specimen";
import { KnowledgePage } from "./knowledge/KnowledgePage";
import { ClosedPage } from "./layout/ClosedPage";
import { loadStudio, MoveToNewRelease, StudioFailed } from "./layout/NewRelease";
import { TopBar } from "./layout/TopBar";
import { FocusOnNavigate, usePageTitle } from "./layout/title";
import { EvidenceSync } from "./learner/useEvidence";
import { NodePage } from "./node/NodePage";
import { PlacementPage } from "./placement/PlacementPage";
import { RequestPage } from "./requests/RequestPage";
import { RoutePage } from "./route/RoutePage";
import { TestPage } from "./selftest/TestPage";
import { Home } from "./start/Home";
import { StartPage } from "./start/StartPage";

/** Studio is a bundle of its own: only its pages load it. */
const StudioRoutes = lazy(() => loadStudio(() => import("./studio/StudioRoutes")));

function NotFound() {
  usePageTitle("Not found");
  const { pathname } = useLocation();
  return (
    <div className="min-h-screen">
      <TopBar />
      <main className="mx-auto flex max-w-2xl flex-col gap-2 px-7 py-8">
        <h1 className="text-[30px] font-semibold tracking-[-0.02em]">Not found</h1>
        <p className="text-[15px] text-ink-2">
          Nothing lives at <code className="font-mono text-[13px]">{pathname}</code>. Try{" "}
          <Link className="text-sel underline" to="/start">
            the Start page
          </Link>
          .
        </p>
      </main>
    </div>
  );
}

export function App() {
  if (useClosed()) return <ClosedPage />;
  return (
    <>
      {/* The evidence log kept in step with the account, on every page (M8.2 D5). */}
      <EvidenceSync />
      <FocusOnNavigate />
      <MoveToNewRelease />
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/start" element={<StartPage />} />
        <Route path="/knowledge" element={<KnowledgePage />} />
        <Route path="/explore" element={<ExplorePage />} />
        <Route path="/tracks" element={<Navigate replace to="/explore" />} />
        <Route path="/request" element={<RequestPage />} />
        <Route path="/route" element={<RoutePage />} />
        <Route path="/test" element={<TestPage />} />
        <Route path="/placement" element={<PlacementPage />} />
        <Route path="/node/:id" element={<NodePage />} />
        <Route path="/sign-in" element={<SignInPage />} />
        <Route path="/sign-in/error" element={<SignInErrorPage />} />
        <Route path="/sign-up" element={<SignUpPage />} />
        <Route path="/account" element={<AccountPage />} />
        <Route path="/reset-password" element={<ForgotPasswordPage />} />
        <Route path="/set-password" element={<SetPasswordPage />} />
        <Route
          path="/studio/*"
          element={
            <StudioFailed>
              <Suspense fallback={null}>
                <StudioRoutes />
              </Suspense>
            </StudioFailed>
          }
        />
        <Route path="/privacy" element={<PrivacyPage />} />
        <Route path="/health" element={<HealthPage />} />
        <Route path="/identity" element={<Specimen />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </>
  );
}
