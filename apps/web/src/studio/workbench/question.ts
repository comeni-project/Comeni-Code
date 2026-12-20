// A try question as the workbench starts one (M4K.3): named by the first free number. The question
// is sent as the API sends it; there is nothing to turn back.
import type { Option, TryQuestion } from "../../api/schema";

export const blankOptions = (): Option[] => [
  { text: "", right: true, misconception: "" },
  { text: "", right: false, misconception: "" },
];

/** The first free id of the form `<node>-q<n>`. */
export function freeId(nodeId: string, questions: readonly { id: string }[]): string {
  const taken = new Set(questions.map((q) => q.id));
  let n = 1;
  while (taken.has(`${nodeId}-q${n}`)) n += 1;
  return `${nodeId}-q${n}`;
}

export const newQuestion = (nodeId: string, questions: readonly { id: string }[]): TryQuestion => ({
  id: freeId(nodeId, questions),
  ask: "",
  answer: { kind: "choice", options: blankOptions() },
  hints: [],
  rationale: "",
});
