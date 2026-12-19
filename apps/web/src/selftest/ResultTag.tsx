// What a self-test said of a topic, as its results and What you know both show it.
import type { Result } from "../learner/log";

export const NAMED: Record<Result, string> = {
  solid: "solid",
  shaky: "shaky",
  "not-yet": "not yet",
};
const TAG: Record<Result, string> = {
  solid: "border border-border-2 text-ink-2",
  shaky: "bg-meas-soft text-meas",
  "not-yet": "bg-open-soft text-open",
};

export function ResultTag({ result }: { result: Result }) {
  return (
    <span className={`shrink-0 rounded-pill px-2.5 py-0.5 text-[12px] font-medium ${TAG[result]}`}>
      {NAMED[result]}
    </span>
  );
}
