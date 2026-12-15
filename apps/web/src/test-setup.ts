import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";
import { resetLearnerStore } from "./learner/shared";

// Testing Library only cleans up automatically when vitest globals are on; they aren't.
afterEach(cleanup);
// Each test starts with an empty evidence store: jsdom has no IndexedDB, so the store is memory.
afterEach(resetLearnerStore);
