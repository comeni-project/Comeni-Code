// One connecting text under review (S9): the text and a note, its flags, the claims and goal it may
// draw on, and its history. Keyed by its text and version by the page, so what is typed starts from
// what is saved and never carries to another (part 6, D6: no effect copies it in).
import { useState } from "react";
import type { RouteTextOut, TextDecisionIn, WeaveReviewOut } from "../../api/schema";
import { PRIMARY, SECONDARY } from "../../layout/buttons";
import { CONTROL } from "../../ui/classes";
import { Field, TextArea } from "../../ui/Field";

const FIELD = `w-full ${CONTROL}`;

/** A reviewer's action on the text, as the review route takes it (approve, edit or rewrite). */
export type Review = (action: TextDecisionIn["action"], text: string, note: string) => void;

export function TextReview({
  item,
  count,
  history,
  locked,
  busy,
  onReview,
}: {
  item: RouteTextOut;
  count: { checked: number; all: number };
  history: WeaveReviewOut["history"];
  /** Stale or still generating: nothing may change. */
  locked: boolean;
  busy: boolean;
  onReview: Review;
}) {
  const [text, setText] = useState(item.text);
  const [note, setNote] = useState("");
  const still = busy || locked;
  return (
    <>
      <section className="flex flex-col gap-3 rounded-panel border border-border bg-surface p-5">
        <h2 className="font-semibold">{item.kind}</h2>
        <p className="text-xs text-ink-3">
          J/K moves between items · {count.checked} of {count.all} checked
        </p>
        <Field label="Connecting text">
          <TextArea
            className={FIELD}
            rows={7}
            maxLength={1000}
            value={text}
            onChange={(e) => setText(e.target.value)}
            disabled={still}
          />
        </Field>
        {item.flags.map((flag) => (
          <p className="text-sm text-open" key={flag}>
            {flag}
          </p>
        ))}
        <Field label="Review note">
          <TextArea
            className={FIELD}
            rows={3}
            maxLength={4000}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </Field>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className={PRIMARY}
            disabled={
              still ||
              !item.text ||
              item.state === "rewriting" ||
              text !== item.text ||
              (item.flags.length > 0 && !note.trim())
            }
            onClick={() => onReview("approve", text, note)}
          >
            Approve
          </button>
          <button
            type="button"
            className={SECONDARY}
            disabled={still || !text.trim()}
            onClick={() => onReview("edit", text, note)}
          >
            Save edit for review
          </button>
          <button
            type="button"
            className={SECONDARY}
            disabled={still || item.state === "rewriting"}
            onClick={() => onReview("rewrite", text, note)}
          >
            Ask for rewrite
          </button>
        </div>
      </section>
      <aside className="flex flex-col gap-3 rounded-panel border border-border bg-surface p-5">
        <h2 className="font-semibold">Permitted claims and goal</h2>
        <ul className="flex flex-col gap-3">
          {item.context.claims.map((claim) => (
            <li key={claim.id} className="text-sm">
              <h3 className="font-medium">{claim.title}</h3>
              <p>{claim.claim}</p>
            </li>
          ))}
        </ul>
        <h3 className="font-medium">Goal</h3>
        {item.context.goals.map((goal) => (
          <p key={goal.id} className="text-sm">
            {goal.title}: {goal.claim}
          </p>
        ))}
        <h3 className="font-medium">Review history</h3>
        {history
          .filter((event) => event.key === item.key)
          .map((event) => (
            <p className="text-xs" key={`${String(event.key)}:${String(event.version)}`}>
              {String(event.actor)} · {String(event.action)} · {String(event.note)}
            </p>
          ))}
      </aside>
    </>
  );
}
