import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { parse } from "yaml";
import { openFile } from "../../yaml/document";
import { KITS, PROBLEM_TEXT } from "./kits.fixture";
import { ProblemForm } from "./ProblemForm";

const finding = (path: string, message: string) => ({ code: "CS1103", path, message });

function form(findings: { code: string; path: string; message: string }[]) {
  const kit = KITS[0] as (typeof KITS)[number];
  render(
    <ProblemForm
      fd={openFile(PROBLEM_TEXT)}
      file={parse(PROBLEM_TEXT) as Record<string, unknown>}
      kit={kit}
      kits={KITS}
      callouts={[]}
      findings={findings}
      disabled={false}
      onText={() => {}}
    />,
  );
}

describe("ProblemForm says each field's findings to its control", () => {
  it.each([
    ["Statement", "statement", "is empty"],
    ["Rung", "rung", "is not the kit's"],
    ["Rationale", "rationale", "is too long"],
    ["Title", "title", "is too long"],
  ])("%s", (name, path, message) => {
    form([finding(path, message)]);
    const control = screen.getByLabelText(name, { selector: "input, select, textarea" });
    expect(control).toHaveAttribute("aria-invalid", "true");
    expect(control).toHaveAccessibleDescription(expect.stringContaining(message));
  });

  it("and its hint", () => {
    form([]);
    expect(screen.getByLabelText("Rung", { selector: "select" })).toHaveAccessibleDescription(
      "the kit’s rung; change it only with a reason",
    );
  });
});
