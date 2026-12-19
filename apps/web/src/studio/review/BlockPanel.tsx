// The open block (M4.9b spec, M4RS.4): as a learner reads it, or what changed since it landed
// (M4RS.2); a question asked before its key shows; the judge's place, empty until M5.
import { useState } from "react";
import type {
  QueuedDraftOut,
  ReviewContentOut,
  ReviewItemOut,
  ReviewQuestionOut,
  StudioFigureOut,
} from "../../api/schema";
import { Body } from "../../node/Body";
import { imageUrl } from "../../node/Picture";
import { ProblemReview } from "../problem/ProblemReview";
import { wordDiff } from "./diff";
import { drawnBy, ReviewQuestion, shownGiven, theKey } from "./ReviewQuestion";

function Links({ name, list }: { name: string; list: { node: string; reason: string }[] }) {
  if (list.length === 0) return null;
  return (
    <p>
      <b className="font-semibold">{name}:</b>{" "}
      {list.map((link) => `${link.node} (${link.reason})`).join("; ")}
    </p>
  );
}

/** Each figure the key shows, by its file's text as written: what a reviewer approves (M6FG.5).
 * One a question drew is in no file, and its reads would give the answer away (M8.6). */
function FigureFiles({ figures }: { figures: StudioFigureOut[] }) {
  const written = figures.filter((figure) => !figure.stem.includes("--"));
  return written.map((figure) => (
    <div key={figure.stem} className="flex flex-col gap-1">
      <span className="font-mono text-[12px] text-ink-3">{`figures/${figure.stem}.yaml`}</span>
      <pre className="overflow-x-auto rounded-[10px] bg-bg px-3.5 py-3 font-mono text-[12.5px] leading-[1.5]">
        {figure.text}
      </pre>
    </div>
  ));
}

function Content({ content, url }: { content: ReviewContentOut; url: (file: string) => string }) {
  if (content.fields !== null) {
    const f = content.fields;
    return (
      <div className="flex flex-col gap-1.5 text-[14px] leading-[1.6]">
        <p className="text-[17px] font-semibold">{f.title}</p>
        <p>{f.claim}</p>
        <p className="text-[13px] text-ink-2">{`${f.region} · ${f.level} · ${f.minutes} minutes`}</p>
        <Links name="Needs" list={f.needs} />
        <Links name="Goes deeper" list={f.goes_deeper} />
        <Links name="Related" list={f.related} />
      </div>
    );
  }
  if (content.block !== null) {
    return (
      <div className="flex flex-col gap-2 text-[14px] leading-[1.65]">
        <Body
          blocks={[content.block]}
          questions={[]}
          pictures={content.image ? { records: [content.image], url } : undefined}
          figures={content.figures ?? []}
        />
        <FigureFiles figures={content.figures ?? []} />
      </div>
    );
  }
  if (content.resource !== null) {
    const r = content.resource;
    return (
      <div className="flex flex-col gap-1 rounded-[10px] bg-bg px-3.5 py-3 text-[13.5px]">
        <span className="font-semibold">{`${r.provider} · ${r.kind}`}</span>
        <a href={r.url} className="break-all text-sel">
          {r.url}
        </a>
        <span className="text-ink-2">{r.covers}</span>
        <span className="text-[12.5px] text-ink-3">{`${r.licence} · ${r.display} · ${r.level}`}</span>
      </div>
    );
  }
  if (content.question !== null) return <Asked question={content.question} />;
  if (content.problem) return <ProblemReview problem={content.problem} />;
  return null;
}

/** A question as it reads, for Changes: its stem, options or steps; its key once answered. */
function Asked({ question }: { question: ReviewQuestionOut }) {
  const stem =
    question.pool === "exam" ? question.stem : [{ kind: "text" as const, markdown: question.ask }];
  return (
    <div className="flex flex-col gap-1.5 text-[14px]">
      <div className="font-semibold">
        <Body blocks={stem} questions={[]} />
      </div>
      {(question.options ?? []).map((option, at) => (
        <span key={option}>{`${"ABCDE"[at] ?? at + 1} · ${option}`}</span>
      ))}
      {(question.steps ?? []).map((step) => (
        <span key={step}>{`· ${step}`}</span>
      ))}
      {question.variants && (
        <span className="font-mono text-[12px] text-ink-3">{drawnBy(question.variants)}</span>
      )}
      {question.kind === "number" && question.unit && (
        <span className="text-ink-2">{`in ${question.unit}`}</span>
      )}
      {question.given !== null && (
        <span className="text-[13px] text-ink-2">
          {`Right answer · ${theKey(question)} · yours ${shownGiven(question)}`}
        </span>
      )}
    </div>
  );
}

function Changes({ item, draft }: { item: ReviewItemOut; draft: QueuedDraftOut }) {
  const now = (file: string) =>
    `/api/studio/drafts/${draft.public_id}/images/${encodeURIComponent(file)}`;
  if (item.change === "new") return <p className="text-[14px] text-ink-2">New in this draft.</p>;
  if (item.change === "same" || item.before === null)
    return <p className="text-[14px] text-ink-2">Unchanged since it landed.</p>;
  const was = item.before.block;
  const is = item.block;
  // A text block's words, or a problem's file (M6PB.6), as a word diff.
  const pair: [string, string] | null =
    was?.kind === "text" && is?.kind === "text"
      ? [was.markdown, is.markdown]
      : item.before.problem && item.problem
        ? [item.before.problem.text, item.problem.text]
        : null;
  if (pair !== null) {
    return (
      <p
        className={`whitespace-pre-wrap leading-[1.65] ${item.problem ? "font-mono text-[12.5px]" : "text-[14px]"}`}
      >
        {wordDiff(pair[0], pair[1]).map((piece, at) => {
          const key = `${at}:${piece.kind}`;
          if (piece.kind === "gone")
            return (
              <del key={key} className="text-ink-3">
                {piece.text}
              </del>
            );
          if (piece.kind === "new")
            return (
              <ins
                key={key}
                className="font-semibold text-ink underline decoration-ink-3 underline-offset-2"
              >
                {piece.text}
              </ins>
            );
          return <span key={key}>{piece.text}</span>;
        })}
      </p>
    );
  }
  return (
    <div className="grid gap-3.5 md:grid-cols-2">
      <div className="flex flex-col gap-1.5">
        <span className="text-[12px] text-ink-3">Before</span>
        <Content content={item.before} url={(file) => imageUrl(draft.node_id, file)} />
      </div>
      <div className="flex flex-col gap-1.5">
        <span className="text-[12px] text-ink-3">Now</span>
        <Content content={item} url={now} />
      </div>
    </div>
  );
}

export function BlockPanel({ draft, item }: { draft: QueuedDraftOut; item: ReviewItemOut }) {
  const [changes, setChanges] = useState(false);
  const label = draft.keys.find((k) => k.key === item.key)?.label ?? item.key;
  // Now is the draft's file; Before, the landed one (M6IM.3).
  const now = (file: string) =>
    `/api/studio/drafts/${draft.public_id}/images/${encodeURIComponent(file)}`;
  const by = draft.contributors.map((c) => c.name || c.email).join(", ");
  return (
    <section
      aria-label="Open block"
      className="flex min-w-0 flex-col gap-3.5 rounded-panel border border-border bg-surface px-5 py-[18px]"
    >
      <div className="flex flex-wrap items-center justify-between gap-2.5">
        <div className="flex flex-col gap-0.5">
          <span className="text-[12px] text-ink-3">{`${draft.title} · ${item.kind} · written by ${by}`}</span>
          <span className="text-[19px] font-semibold">{label}</span>
        </div>
        <div
          role="tablist"
          aria-label="Show"
          className="flex rounded-[10px] border border-border bg-bg p-[3px]"
        >
          {(["Standalone", "Changes"] as const).map((name) => {
            const on = (name === "Changes") === changes;
            return (
              <button
                key={name}
                type="button"
                role="tab"
                aria-selected={on}
                onClick={() => setChanges(name === "Changes")}
                className={`rounded-[7px] px-3 py-1 text-[12.5px] ${on ? "bg-surface font-semibold shadow-sm" : "text-ink-2"}`}
              >
                {name}
              </button>
            );
          })}
        </div>
      </div>
      {changes ? (
        <Changes item={item} draft={draft} />
      ) : item.question !== null ? (
        <>
          <ReviewQuestion
            revision={draft.revision}
            draftId={draft.public_id}
            question={item.question}
            figures={item.figures ?? []}
            changed={item.change === "changed"}
          />
          <FigureFiles figures={item.figures ?? []} />
        </>
      ) : (
        <Content content={item} url={now} />
      )}
      {item.score && (
        <div className="flex flex-col gap-1 rounded-[10px] border border-border bg-bg px-3.5 py-3 text-[12.5px]">
          <span className="font-semibold">
            Judge · {item.score.overall}/5 · {item.score.version}
          </span>
          <span className="text-ink-3">{item.score.model}</span>
          {Object.entries(item.score.parts).map(([name, part]) => (
            <p key={name} className="text-ink-2">
              <b>{`${name} · ${part.score}/5:`}</b> {part.reason}
            </p>
          ))}
        </div>
      )}
    </section>
  );
}
