import { render } from "@testing-library/react";
import { expect, it } from "vitest";
import { Body } from "./Body";

it("keeps its prose and formulas in the page when it draws again", () => {
  const blocks = [{ kind: "text" as const, markdown: "One $x^2$ here.\n\n## Two\n" }];
  const { container, rerender } = render(<Body blocks={blocks} questions={[]} />);
  const before = [...container.querySelectorAll("p, h2, .katex")];
  expect(before.length).toBeGreaterThan(2);
  rerender(<Body blocks={blocks} questions={[]} />);
  expect([...container.querySelectorAll("p, h2, .katex")].every((e, i) => e === before[i])).toBe(
    true,
  );
});
