import { describe, expect, it } from "vitest";
import { newQuestion } from "./question";

describe("question", () => {
  it("names a new question by the first free number", () => {
    expect(newQuestion("k-mers", [{ id: "k-mers-q1" }, { id: "k-mers-q3" }]).id).toBe("k-mers-q2");
  });

  it("starts a choice with two empty options, the first right", () => {
    expect(newQuestion("k-mers", []).answer).toEqual({
      kind: "choice",
      options: [
        { text: "", right: true, misconception: "" },
        { text: "", right: false, misconception: "" },
      ],
    });
  });
});
