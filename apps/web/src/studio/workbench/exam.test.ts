import { describe, expect, it } from "vitest";
import type { DraftNodeOut, ExamQuestion } from "../../api/schema";
import { answeredBy, optionFigures } from "../../body/grading";
import { examQuestion, NODE } from "./draft.fixture";
import { newExamQuestion, sent, stemIn, testAskOf } from "./exam";

describe("exam questions as the editor holds them", () => {
  it("names a new one by the first id free in both pools (CS0811)", () => {
    const node = {
      ...NODE,
      questions: [{ id: "k-mers-q1" }],
      exam: [examQuestion("k-mers-q2", "draft")],
    } as DraftNodeOut;
    const q = newExamQuestion("k-mers", node);
    expect(q.id).toBe("k-mers-q3");
    expect(q).toMatchObject({
      answer: { kind: "choice" },
      title: "",
      stem: [{ kind: "text", markdown: "" }],
      level: null,
    });
    expect(q.answer.kind === "choice" && q.answer.options).toHaveLength(3);
  });

  it("ends each stem block's last line and strips spaces at line ends (CS0823)", () => {
    expect(
      stemIn([
        { kind: "text", markdown: "One  \ntwo " },
        { kind: "sequence", letters: "ACG" },
      ]),
    ).toEqual([
      { kind: "text", markdown: "One\ntwo\n" },
      { kind: "sequence", letters: "ACG\n" },
    ]);
  });

  it("strips spaces at line ends in a sequence block too, as pasted letters bring them (#268)", () => {
    expect(stemIn([{ kind: "sequence", letters: "ACGT \nTTGA  " }])).toEqual([
      { kind: "sequence", letters: "ACGT\nTTGA\n" },
    ]);
  });

  it("drops empty lines from accepted answers and empty blocks from the stem", () => {
    const q: ExamQuestion = {
      ...examQuestion("a", "draft"),
      answer: { kind: "sequence", value: "x", accept: ["x", ""] },
      stem: [
        { kind: "text", markdown: "" },
        { kind: "text", markdown: "Hi" },
      ],
    };
    expect(sent(q)).toMatchObject({
      answer: { accept: ["x"] },
      stem: [{ kind: "text", markdown: "Hi\n" }],
    });
  });
});

describe("a question as a test asks it", () => {
  it("is drawn from what the editor holds, stem as sent", () => {
    const q: ExamQuestion = {
      ...examQuestion("a", "draft", "choice"),
      stem: [{ kind: "text", markdown: "Hi  " }],
    };
    expect(testAskOf(q)).toEqual({ stem: [{ kind: "text", markdown: "Hi\n" }], answer: q.answer });
  });

  it("asks an order by the steps written so far", () => {
    const q: ExamQuestion = {
      ...examQuestion("a", "draft"),
      answer: { kind: "order", steps: ["one", " ", "two"] },
    };
    expect(testAskOf(q).answer).toEqual({ kind: "order", steps: ["one", "two"] });
  });
});

describe("a stem's images and figures (#369)", () => {
  it("keeps them, their caption's last line ended", () => {
    expect(
      stemIn([
        { kind: "text", markdown: "Two transcripts:" },
        { kind: "figure", file: "two-transcripts", caption: "Reads and lengths." },
        { kind: "image", file: "kmers.png", caption: "Three reads.\n" },
      ]),
    ).toEqual([
      { kind: "text", markdown: "Two transcripts:\n" },
      { kind: "figure", file: "two-transcripts", caption: "Reads and lengths.\n" },
      { kind: "image", file: "kmers.png", caption: "Three reads.\n" },
    ]);
  });
});

describe("a test's ask of figure answers and figure options (#410, M6FA.7)", () => {
  it("names each option's figure and a figure question's figure", () => {
    const options = testAskOf({
      ...examQuestion("w", "draft", "choice"),
      answer: {
        kind: "choice",
        options: [
          { text: "", figure: "options-tip", right: false, plain: true },
          { text: "", figure: "options-bubble", right: true },
          { text: "Neither graph", right: false, plain: true },
        ],
      },
    });
    expect(optionFigures(options.answer)).toEqual(["options-tip", "options-bubble"]);
    const asked = testAskOf({
      ...examQuestion("e", "draft"),
      answer: { kind: "figure", figure: "error-bubble" },
      stem: [
        { kind: "text", markdown: "Click a k-mer.\n" },
        { kind: "figure", file: "error-bubble", caption: "The figure.\n" },
      ],
    });
    expect(answeredBy(asked.answer)).toBe("error-bubble");
  });
});
