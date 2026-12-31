import { describe, expect, it } from "vitest";
import { homeFor, pageAt, pagesFor } from "./pages";

describe("Studio's pages", () => {
  it("finds the page a path is on", () => {
    expect(pageAt("/studio/people")?.label).toBe("People");
    expect(pageAt("/studio/drafts/d-1")?.label).toBe("Drafts");
    expect(pageAt("/studio")).toBeUndefined();
  });

  it("gives each role the pages it can open", () => {
    expect(pagesFor("operator", true).map((page) => page.label)).toEqual([
      "Skeletons",
      "Tracks",
      "Implementing",
      "Requests",
      "Drafts",
      "Assistant",
      "Review",
      "Land",
      "AI",
      "Settings",
      "People",
    ]);
    expect(pagesFor("author", true).map((page) => page.label)).toEqual([
      "Skeletons",
      "Implementing",
      "Requests",
      "Drafts",
      "Assistant",
    ]);
    expect(pagesFor("", true)).toEqual([]);
  });

  it("offers Review to reviewers and above", () => {
    expect(pagesFor("author", true).map((p) => p.label)).not.toContain("Review");
    expect(pagesFor("reviewer", true).map((p) => p.label)).toContain("Review");
    expect(pageAt("/studio/review")?.minRole).toBe("reviewer");
  });

  it("offers Land to operators only", () => {
    expect(pagesFor("reviewer", true).map((p) => p.label)).not.toContain("Land");
    expect(pageAt("/studio/land")?.minRole).toBe("operator");
  });

  it("offers a learners' site what is its own, and nothing for writing", () => {
    const labels = (role: string) => pagesFor(role, false).map((page) => page.label);
    expect(labels("operator")).toEqual(["Tracks", "AI", "Settings", "People"]);
    expect(labels("reviewer")).toEqual(["Tracks"]);
    expect(labels("author")).toEqual([]);
  });

  it("opens on Drafts where lessons are written, and else on the first page there is", () => {
    expect(homeFor("reviewer", true)?.label).toBe("Drafts");
    expect(homeFor("reviewer", false)?.label).toBe("Tracks");
    expect(homeFor("author", false)).toBeUndefined();
  });
});
