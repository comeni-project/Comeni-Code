import { describe, expect, it } from "vitest";
import { canActAs } from "./accounts";

describe("canActAs", () => {
  it("ranks the roles as roles.py does", () => {
    expect(canActAs("operator", "reviewer")).toBe(true);
    expect(canActAs("reviewer", "operator")).toBe(false);
    expect(canActAs("author", "author")).toBe(true);
    expect(canActAs("", "author")).toBe(false);
  });
});
