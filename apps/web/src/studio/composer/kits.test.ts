import { describe, expect, it } from "vitest";
import { STUDIO_KITS } from "./kits";

describe("a kit as Studio knows it", () => {
  it("is one record: its tasks' words, its sheets and what it computed, for every kit", () => {
    for (const [component, kit] of Object.entries(STUDIO_KITS)) {
      expect(Object.keys(kit).sort(), component).toEqual(["headline", "says", "sheets", "tasks"]);
    }
  });

  it("says what a domain kit computed, and nothing for a general one", () => {
    expect(STUDIO_KITS["kmer-graph"].says).toBeTypeOf("function");
    expect(STUDIO_KITS.table.says).toBeNull();
  });
});
