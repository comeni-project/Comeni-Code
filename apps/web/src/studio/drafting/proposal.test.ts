// Conflict resolution's shared cases (N5): the server's `resolve` reads the same file
// (apps/api/tests/test_shared_cases.py), so the preview and the save agree.
import { describe, expect, it } from "vitest";
import cases from "../../../../../tests/fixtures/resolution-cases.json";
import type { ProposalOut } from "../../api/schema";
import { resolved } from "./proposal";

describe("resolved, as the server resolves", () => {
  for (const one of cases.cases) {
    it(one.name, () => {
      const proposal = {
        candidate: one.candidate,
        conflicts: one.conflicts,
      } as unknown as ProposalOut;
      if ("refused" in one) expect(() => resolved(proposal, one.choices)).toThrow();
      else expect(resolved(proposal, one.choices)).toEqual(one.value);
    });
  }
});
