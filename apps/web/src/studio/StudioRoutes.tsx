// Everything under /studio, in a bundle of its own: a learner never downloads it (App.tsx).
import { Route, Routes } from "react-router";
import { AIPage } from "./ai/AIPage";
import { AssistantPage } from "./assistant/AssistantPage";
import { ComposerPage } from "./composer/ComposerPage";
import { DraftsPage } from "./drafts/DraftsPage";
import { ImplementingPage } from "./implementing/ImplementingPage";
import { LandPage } from "./land/LandPage";
import { PeoplePage } from "./people/PeoplePage";
import { RequestsPage } from "./requests/RequestsPage";
import { ReviewPage } from "./review/ReviewPage";
import { StudioHome } from "./StudioHome";
import { StudioShell } from "./StudioShell";
import { SettingsPage } from "./settings/SettingsPage";
import { SkeletonsPage } from "./skeletons/SkeletonsPage";
import { TracksPage } from "./tracks/TracksPage";
import { PreviewPage } from "./workbench/PreviewPage";
import { WorkbenchPage } from "./workbench/WorkbenchPage";

export default function StudioRoutes() {
  return (
    <Routes>
      <Route element={<StudioShell />}>
        <Route index element={<StudioHome />} />
        <Route path="drafts" element={<DraftsPage />} />
        <Route path="skeletons" element={<SkeletonsPage />} />
        <Route path="tracks" element={<TracksPage />} />
        <Route path="implementing" element={<ImplementingPage />} />
        <Route path="requests" element={<RequestsPage />} />
        <Route path="assistant" element={<AssistantPage />} />
        <Route path="drafts/:id" element={<WorkbenchPage />} />
        <Route path="drafts/:id/preview" element={<PreviewPage />} />
        <Route path="drafts/:id/figures/:stem" element={<ComposerPage />} />
        <Route path="review" element={<ReviewPage />} />
        <Route path="land" element={<LandPage />} />
        <Route path="ai" element={<AIPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="people" element={<PeoplePage />} />
        <Route path="*" element={<p className="text-[15px] text-ink-2">Nothing lives here.</p>} />
      </Route>
    </Routes>
  );
}
