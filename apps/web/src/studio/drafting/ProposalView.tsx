// A drafting proposal (M5): where it stands; once ready, the judge's scores, the current and
// proposed versions side by side, each conflict to resolve, and Keep; its findings, sources and
// call receipt; and Discard.
import type { ProposalOut } from "../../api/schema";
import { PRIMARY, SECONDARY } from "../../layout/buttons";
import { Field, TextArea } from "../../ui/Field";
import { readable } from "./proposal";

const FIELD = "w-full rounded-control border border-border-2 bg-bg px-3 py-2 text-[13px]";

export function ProposalView({
  proposal,
  kind,
  resolutions,
  custom,
  onChoose,
  onCustom,
  canKeep,
  using,
  onKeep,
  busy,
  onDiscard,
}: {
  proposal: ProposalOut;
  kind: ProposalOut["kind"];
  /** Each conflict's choice (human, model or base), by its path. */
  resolutions: Record<string, unknown>;
  /** Each conflict's own value, as JSON typed, by its path. */
  custom: Record<string, string>;
  onChoose: (path: string, choice: "human" | "model" | "base") => void;
  onCustom: (path: string, text: string) => void;
  canKeep: boolean;
  /** Its data go to the composer (Use), not into the draft (Keep). */
  using: boolean;
  onKeep: () => void;
  busy: boolean;
  onDiscard: () => void;
}) {
  return (
    <>
      <p role="status" className="text-[13px]">
        {proposal.state === "queued"
          ? "Waiting for the worker…"
          : proposal.state === "running"
            ? "Drafting…"
            : proposal.state}
        {proposal.code && ` · ${proposal.code}`} {proposal.detail}
      </p>
      {proposal.state === "ready" && (
        <>
          {proposal.evaluations.length > 0 && (
            <section
              aria-label="Judge score and redraft history"
              className="rounded-control border border-border bg-bg p-3"
            >
              <h4 className="text-[13px] font-semibold">
                {`Judge score · ${proposal.evaluations.length} ${proposal.evaluations.length === 1 ? "attempt" : "attempts"}`}
              </h4>
              <div className="mt-2 flex flex-col gap-2">
                {proposal.evaluations.map((attempt, at) => {
                  const score = attempt.score as {
                    overall?: number;
                    version?: string;
                    parts?: Record<string, { score: number; reason: string }>;
                  } | null;
                  return (
                    <details key={`${String(attempt.number)}:${String(attempt.judge_call_id)}`}>
                      <summary className="cursor-pointer text-[12.5px]">
                        {score
                          ? `Attempt ${at + 1} · ${score.overall}/5 · ${score.version}`
                          : `Attempt ${at + 1} · unscored`}
                      </summary>
                      {score?.parts &&
                        Object.entries(score.parts).map(([name, part]) => (
                          <p key={name} className="ml-3 mt-1 text-[12px] text-ink-2">
                            <b>{`${name} · ${part.score}/5:`}</b> {part.reason}
                          </p>
                        ))}
                      {attempt.detail && (
                        <p className="ml-3 mt-1 text-[12px] text-ink-2">{String(attempt.detail)}</p>
                      )}
                      {typeof attempt.candidate === "object" && attempt.candidate !== null && (
                        <pre className="ml-3 mt-1 whitespace-pre-wrap break-words text-[12px]">
                          {readable(attempt.candidate)}
                        </pre>
                      )}
                    </details>
                  );
                })}
              </div>
            </section>
          )}
          <div
            className="grid min-w-0 gap-3"
            style={{ gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 260px), 1fr))" }}
          >
            {[
              ["Your current version", proposal.current],
              [
                "Proposed version",
                kind === "resource"
                  ? proposal.candidates.find((c) => c.id === proposal.candidate?.candidate_id)
                  : proposal.candidate,
              ],
            ].map(([label, value]) => (
              <div
                key={String(label)}
                className="max-h-[360px] min-w-0 overflow-auto rounded-control border border-border bg-bg p-3"
              >
                <h4 className="mb-2 text-[13px] font-semibold">{String(label)}</h4>
                <pre className="whitespace-pre-wrap break-words font-sans text-[13px] leading-relaxed">
                  {readable(value)}
                </pre>
              </div>
            ))}
          </div>
          {proposal.conflicts.map((c) => (
            <fieldset key={String(c.path)} className="rounded-control border border-open p-3">
              <legend className="text-[13px]">Resolve {String(c.path) || "this item"}</legend>
              <p className="text-[12px] text-ink-2">{String(c.reason ?? "Overlapping changes")}</p>
              {(["human", "model", "base"] as const).map((choice) => (
                <label key={choice} className="my-2 block text-[13px]">
                  <input
                    // own control: which of two texts to keep, each shown whole
                    type="radio"
                    name={`conflict-${String(c.path)}`}
                    checked={
                      (resolutions[String(c.path)] as { choice?: string })?.choice === choice
                    }
                    onChange={() => onChoose(String(c.path), choice)}
                  />{" "}
                  {choice === "human"
                    ? "Keep your version"
                    : choice === "model"
                      ? "Use model version"
                      : "Use baseline"}
                  <pre className="whitespace-pre-wrap font-sans text-[12px]">
                    {readable(c[choice])}
                  </pre>
                </label>
              ))}
              <Field label="Custom value (JSON)" className="text-[12px]">
                <TextArea
                  className={FIELD}
                  value={custom[String(c.path)] ?? ""}
                  onChange={(e) => onCustom(String(c.path), e.target.value)}
                />
              </Field>
            </fieldset>
          ))}
          <button className={PRIMARY} type="button" disabled={!canKeep} onClick={onKeep}>
            {using ? "Use these data" : "Keep in draft"}
          </button>
        </>
      )}
      {proposal.findings.map((f) => (
        <p key={`${String(f.code)}:${String(f.message)}`} className="text-[12px] text-open">
          {String(f.code)} {String(f.message)}
        </p>
      ))}
      {proposal.sources.length > 0 && (
        <details className="text-[12px] text-ink-2">
          <summary className="cursor-pointer">Supplied sources</summary>
          {proposal.sources.map((source) => (
            <div key={String(source.id)} className="mt-2">
              <p>
                {String(source.title)} · {String(source.licence)}
              </p>
              <p>{String(source.url)}</p>
              <p className="whitespace-pre-wrap">{String(source.excerpt)}</p>
              <p>{source.public ? "Public reference" : "Private reference"}</p>
            </div>
          ))}
        </details>
      )}
      {proposal.receipt && (
        <details className="text-[12px] text-ink-2">
          <summary className="cursor-pointer">Call receipt</summary>
          <pre className="whitespace-pre-wrap">{readable(proposal.receipt)}</pre>
        </details>
      )}
      {!["accepted", "discarded"].includes(proposal.state) && (
        <button className={SECONDARY} type="button" disabled={busy} onClick={onDiscard}>
          Discard proposal
        </button>
      )}
    </>
  );
}
