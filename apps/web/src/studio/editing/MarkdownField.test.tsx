import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MarkdownField } from "./MarkdownField";

describe("MarkdownField", () => {
  it("names its box, and says its hint and errors to it", () => {
    render(
      <MarkdownField label="Statement" value="" onChange={() => {}} errors={["no statement"]} />,
    );
    const box = screen.getByRole("textbox", { name: "Statement" });
    expect(box).toHaveAttribute("aria-invalid", "true");
    expect(box).toHaveAccessibleDescription(
      "A formula is written $…$; write a dollar sign as \\$. no statement",
    );
  });

  it("is valid with no errors", () => {
    render(<MarkdownField label="Statement" value="" onChange={() => {}} />);
    expect(screen.getByRole("textbox", { name: "Statement" })).toHaveAttribute(
      "aria-invalid",
      "false",
    );
  });
});
