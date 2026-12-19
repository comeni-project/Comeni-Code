// The paths the app answers (M3 part 3 spec, M3P3.2). Part 4 adds /route, part 5 /node/:id.
import { Navigate, Route, Routes, useLocation } from "react-router";
import { AccountPage } from "./account/AccountPage";
import { JoinPage } from "./account/JoinPage";
import { RequestResetPage, ResetPasswordPage } from "./account/ResetPassword";
import { SignInErrorPage } from "./account/SignInErrorPage";
import { SignInPage } from "./account/SignInPage";
import { SignUpPage } from "./account/SignUpPage";
import { ExplorePage } from "./explore/ExplorePage";
import { HealthPage } from "./health/HealthPage";
import { Specimen } from "./identity/Specimen";
import { KnowledgePage } from "./knowledge/KnowledgePage";
import { TopBar } from "./layout/TopBar";
import { EvidenceSync } from "./learner/useEvidence";
import { NodePage } from "./node/NodePage";
import { PlacementPage } from "./placement/PlacementPage";
import { RequestPage } from "./requests/RequestPage";
import { RoutePage } from "./route/RoutePage";
import { TestPage } from "./selftest/TestPage";
import { Home } from "./start/Home";
import { StartPage } from "./start/StartPage";
import { AIPage } from "./studio/ai/AIPage";
import { AssistantPage } from "./studio/assistant/AssistantPage";
import { ComposerPage } from "./studio/composer/ComposerPage";
import { DraftsPage } from "./studio/drafts/DraftsPage";
import { ImplementingPage } from "./studio/implementing/ImplementingPage";
import { LandPage } from "./studio/land/LandPage";
import { RequestsPage } from "./studio/requests/RequestsPage";
import { ReviewPage } from "./studio/review/ReviewPage";
import { StudioHome } from "./studio/StudioHome";
import { StudioShell } from "./studio/StudioShell";
import { SkeletonsPage } from "./studio/skeletons/SkeletonsPage";
import { TeamPage } from "./studio/team/TeamPage";
import { TracksPage as WeaveReviewPage } from "./studio/tracks/TracksPage";
import { PreviewPage } from "./studio/workbench/PreviewPage";
import { WorkbenchPage } from "./studio/workbench/WorkbenchPage";

function NotFound() {
  const { pathname } = useLocation();
  return (
    <div className="min-h-screen">
      <TopBar />
      <main className="mx-auto flex max-w-2xl flex-col gap-2 px-7 py-8">
        <h1 className="text-[30px] font-semibold tracking-[-0.02em]">Not found</h1>
        <p className="text-[15px] text-ink-2">
          Nothing lives at <code className="font-mono text-[13px]">{pathname}</code>. Try{" "}
          <a className="text-sel underline" href="/start">
            the Start page
          </a>
          .
        </p>
      </main>
    </div>
  );
}

export function App() {
  return (
    <>
      {/* The evidence log kept in step with the account, on every page (M8.2 D5). */}
      <EvidenceSync />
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
        <Route path="/join" element={<JoinPage />} />
        <Route path="/join/:token" element={<JoinPage />} />
        <Route path="/reset-password" element={<RequestResetPage />} />
        <Route path="/reset-password/:key" element={<ResetPasswordPage />} />
        <Route path="/studio" element={<StudioShell />}>
          <Route index element={<StudioHome />} />
          <Route path="drafts" element={<DraftsPage />} />
          <Route path="skeletons" element={<SkeletonsPage />} />
          <Route path="tracks" element={<WeaveReviewPage />} />
          <Route path="implementing" element={<ImplementingPage />} />
          <Route path="requests" element={<RequestsPage />} />
          <Route path="assistant" element={<AssistantPage />} />
          <Route path="drafts/:id" element={<WorkbenchPage />} />
          <Route path="drafts/:id/preview" element={<PreviewPage />} />
          <Route path="drafts/:id/figures/:stem" element={<ComposerPage />} />
          <Route path="review" element={<ReviewPage />} />
          <Route path="land" element={<LandPage />} />
          <Route path="ai" element={<AIPage />} />
          <Route path="team" element={<TeamPage />} />
          <Route path="*" element={<p className="text-[15px] text-ink-2">Nothing lives here.</p>} />
        </Route>
        <Route path="/health" element={<HealthPage />} />
        <Route path="/identity" element={<Specimen />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </>
  );
}
