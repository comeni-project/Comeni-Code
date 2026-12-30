import { describe, expect, it } from "vitest";
import { newQuestion } from "./question";

describe("question", () => {
  it("never gives a new question an id another had: a deleted one's answers would count", () => {
    const made = Array.from({ length: 500 }, () => newQuestion("k-mers").id);
    expect(new Set(made).size).toBe(500);
    for (const id of made) expect(id).toMatch(/^k-mers-q-[a-z0-9]{8}$/);
  });

  it("starts a choice with two empty options, the first right", () => {
    expect(newQuestion("k-mers").answer).toEqual({
      kind: "choice",
      options: [
        { text: "", right: true, misconception: "" },
        { text: "", right: false, misconception: "" },
      ],
    });
  });
});
