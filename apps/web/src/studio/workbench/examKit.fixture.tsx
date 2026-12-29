// The Exam pool's tests (M4.8d): the workbench opened on its Exam pool tab, a draft holding `exam`,
// its checklist with nothing to say, and any further answers the test needs.
import { Route } from "react-router";
import type { DraftOut, ExamQuestion } from "../../api/schema";
import { type Answer, answering, renderAt, signedInAs } from "../../test-kit.fixture";
import { APPROVED, DRAFT, NODE } from "./draft.fixture";
import { WorkbenchPage } from "./WorkbenchPage";

export function renderPool(
  exam: ExamQuestion[],
  extra: Record<string, Answer> = {},
  draft: Partial<DraftOut> = {},
) {
  const fake = answering({
    "GET /api/me": signedInAs("author"),
    "GET /api/studio/drafts/d-1": {
      body: {
        ...DRAFT,
        ...draft,
        node: {
          ...NODE,
          ...draft.node,
          exam,
          approved: exam.filter((q) => APPROVED.has(q)).map((q) => q.id),
        },
      },
    },
    // A save waits for Checks to be asked again (useDraftEdit), so the pool's tests answer it.
    "GET /api/studio/drafts/d-1/checklist": {
      body: { passed: true, items: [], problems: [], questions: [] },
    },
    ...extra,
  });
  renderAt(
    "/studio/drafts/d-1?tab=exam",
    <Route path="/studio/drafts/:id" element={<WorkbenchPage />} />,
  );
  return fake;
}
