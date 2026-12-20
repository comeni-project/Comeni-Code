import { render } from "@testing-library/react";
import { expect, it } from "vitest";
import { LEVELS } from "../api/vocabulary";
import { LevelTag } from "./tags";

it("fills one bar more at each level (#558)", () => {
  const filled = LEVELS.map(
    (level) =>
      render(<LevelTag level={level} />).container.querySelectorAll("rect:not([opacity])").length,
  );
  expect(filled).toEqual([0, 1, 2, 3, 4]);
});
