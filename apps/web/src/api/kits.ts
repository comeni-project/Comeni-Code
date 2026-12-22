// GET /api/studio/problem-kits (M6.8b spec, M6PB.4): what the problem builder knows about each kit.
import { getJson } from "./client";
import type { ExamPoolOut, FigureKitOut, ProblemKitOut, QuestionKitOut } from "./schema";

export const fetchKits = (signal?: AbortSignal): Promise<ProblemKitOut[]> =>
  getJson<ProblemKitOut[]>("/api/studio/problem-kits", signal);

/** What the exam builder knows about each question kit (M8.6 spec, V6). */
export const fetchQuestionKits = (signal?: AbortSignal): Promise<QuestionKitOut[]> =>
  getJson<QuestionKitOut[]>("/api/studio/question-kits", signal);

/** A draft's saved exam question, drawn from a seed. */
export const fetchDrawn = (
  draftId: string,
  id: string,
  seed: number,
  signal?: AbortSignal,
): Promise<ExamPoolOut> =>
  getJson<ExamPoolOut>(`/api/studio/drafts/${draftId}/exam/${id}/drawn?seed=${seed}`, signal);

/** What the composer knows about each figure kit (part 8 spec, K5): its data's schema, a starter
 * and what it derives, and its tasks' fields. */
export const fetchFigureKits = (signal?: AbortSignal): Promise<FigureKitOut[]> =>
  getJson<FigureKitOut[]>("/api/studio/figure-kits", signal);
