// The end of a node page (M8.2 D7): Known, with I've forgotten this; or, on a node with nothing
// to check, I've got this. A node with checks becomes known when they are passed, here, once.
// Ink only: settled spends no colour (invariant 11).
import { useEffect, useRef } from "react";
import { checksOf, passed } from "../learner/known";
import { useEvidence } from "../learner/useEvidence";

type Checked = {
  id: string;
  questions: readonly { id: string }[];
  problem?: { kit: string } | null;
};

export function Known({ node, big = false }: { node: Checked; big?: boolean }) {
  const { entries, known, append } = useEvidence();
  const checks = checksOf(node);
  const isKnown = known.has(node.id);
  const ready = checks.length > 0 && passed(checks, node.id, entries);
  // One mark per pass, even if the effect runs twice before the cache shows it.
  const marked = useRef<string | null>(null);
  useEffect(() => {
    if (isKnown || !ready || marked.current === node.id) return;
    marked.current = node.id;
    append(node.id, { kind: "known", source: "checks" });
  }, [append, isKnown, ready, node.id]);
  useEffect(() => {
    if (!isKnown && !ready) marked.current = null;
  }, [isKnown, ready]);

  const size = big ? "text-[19px]" : "text-[15px]";
  const box = `flex items-center gap-3 rounded-[10px] border border-border bg-surface ${
    big ? "rounded-[14px] px-[22px] py-[18px]" : "px-4 py-3"
  }`;
  if (isKnown) {
    return (
      <section aria-label="Known" className={box}>
        <span className={`inline-flex items-center gap-2 font-semibold text-ink ${size}`}>
          <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden="true">
            <path
              d="M3 8.5l3 3 7-7"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          Known
        </span>
        <span className="text-ink-3">·</span>
        <button
          type="button"
          onClick={() => append(node.id, { kind: "forgotten" })}
          className={`text-ink-2 underline hover:text-ink ${big ? "text-[17px]" : "text-[13px]"}`}
        >
          I've forgotten this
        </button>
      </section>
    );
  }
  if (checks.length > 0) return null;
  return (
    <div className={box}>
      <button
        type="button"
        onClick={() => append(node.id, { kind: "known", source: "own-word" })}
        className={`rounded-[9px] border-[1.5px] border-ink bg-surface font-semibold text-ink hover:bg-bg ${size} ${
          big ? "rounded-xl px-[22px] py-3" : "px-3.5 py-[7px]"
        }`}
      >
        I've got this
      </button>
    </div>
  );
}
