// Figures that ask a question, as the page receives them, for tests (M6.6b spec, M6FA.8): the
// de Bruijn page's trace and pick, and four small graphs drawn as options, marks hidden. What they
// derive is the server's (../served.fixture.ts).
import { answer } from "../served.fixture";

export const PATH = ["ACG", "CGT", "GTT", "TTA", "TAG"];
export const TRACE_PATH = answer("trace-path");
export const ERROR_BUBBLE = answer("error-bubble");
export const OPTIONS = ["options-tip", "options-bubble", "options-clean", "options-loop"].map(
  answer,
);
