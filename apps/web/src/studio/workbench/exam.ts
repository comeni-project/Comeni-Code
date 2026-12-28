// An exam question as the builder holds and sends it (M4.8d spec, M4P.5): a new one named in both
// pools, and the stem as it is sent.
import type { DraftNodeOut, ExamQuestion } from "../../api/schema";
import type { Block } from "../../body/body";
import type { AnswerOf, Kind } from "../../body/grading";
import { testAsk } from "../../exam/grade";
import { ended, textOf, withText } from "../../node/blockText";
import type { TestAsk } from "../../node/TestQuestion";
import { blankExamOptions } from "./AnswerEditor";
import { freeId } from "./question";

export const newExamQuestion = (nodeId: string, node: DraftNodeOut): ExamQuestion => ({
  id: freeId(nodeId, [...node.questions, ...node.exam]),
  title: "",
  claim: "",
  stem: [{ kind: "text", markdown: "" }],
  level: null,
  answer: { kind: "choice", options: blankExamOptions() },
  rationale: "",
});

/** Spaces at a line's end: Markdown's hard break, which a stem cannot hold (CS0823). */
const trimmed = (text: string) =>
  text
    .split("\n")
    .map((line) => line.replace(/ +$/, ""))
    .join("\n");

/** The stem as sent: each block's last line ended (#256), spaces at line ends gone, empty blocks
 * dropped. */
export function stemIn(stem: Block[]): Block[] {
  return stem.flatMap((block): Block[] => {
    const text = trimmed(textOf(block) ?? "");
    // An image or figure is kept whole, whatever its caption: it places a file (#369).
    return text.trim() === "" && !("file" in block) ? [] : [ended(withText(block, text))];
  });
}

/** What the editor tidies of an answer, kind by kind: what it sends (no blank accepted form) and
 * what its preview asks (no blank step, while one is being written). */
const TIDIED: {
  [K in Kind]: {
    sent: (answer: AnswerOf<K>) => AnswerOf<K>;
    asked: (answer: AnswerOf<K>) => AnswerOf<K>;
  };
} = {
  choice: { sent: (a) => a, asked: (a) => a },
  number: { sent: (a) => a, asked: (a) => a },
  sequence: {
    sent: (a) => ({ ...a, accept: (a.accept ?? []).filter((form) => form.trim() !== "") }),
    asked: (a) => a,
  },
  order: {
    sent: (a) => a,
    asked: (a) => ({ ...a, steps: a.steps.filter((s) => s.trim() !== "") }),
  },
  figure: { sent: (a) => a, asked: (a) => a },
};

export const tidied = <K extends Kind>(answer: AnswerOf<K>, how: "sent" | "asked"): AnswerOf<K> =>
  (TIDIED[answer.kind] as unknown as (typeof TIDIED)[K])[how](answer);

/** The question as sent: its stem as `stemIn` makes it, and accepted answers without blank lines. */
export function sent(question: ExamQuestion): ExamQuestion {
  const { answer } = question;
  return {
    ...question,
    stem: stemIn(question.stem),
    answer: answer.kind === "varied" ? answer : tidied(answer, "sent"),
  };
}

/** The question as a test asks it (M4P.7), drawn from what the editor holds: the stem as sent,
 * and the steps written so far. */
export function testAskOf(question: ExamQuestion): TestAsk {
  const ask = testAsk(sent(question));
  return { ...ask, answer: tidied(ask.answer, "asked") };
}
