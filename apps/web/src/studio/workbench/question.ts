// A try question as the workbench starts one (M4K.3). The question is sent as the API sends it; there is nothing to turn back.
import type { Option, TryQuestion } from "../../api/schema";

export const blankOptions = (): Option[] => [
  { text: "", right: true, misconception: "" },
  { text: "", right: false, misconception: "" },
];

const LETTERS = "abcdefghijklmnopqrstuvwxyz234567"; // 32, so a byte's low five bits choose evenly

/** An id no question had before (issue 616): counted up, a deleted question's id went to the next
 * one, and a learner's right answer to the first with it. */
export function freshId(nodeId: string): string {
  const drawn = crypto.getRandomValues(new Uint8Array(8));
  return `${nodeId}-q-${Array.from(drawn, (byte) => LETTERS[byte & 31]).join("")}`;
}

export const newQuestion = (nodeId: string): TryQuestion => ({
  id: freshId(nodeId),
  ask: "",
  answer: { kind: "choice", options: blankOptions() },
  hints: [],
  rationale: "",
});
