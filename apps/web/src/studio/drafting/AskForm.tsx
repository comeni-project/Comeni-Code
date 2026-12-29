// What a person asks a model for (M5): what should change, a source or teaching note, and for a
// resource a candidate; then Ask.
import { useState } from "react";
import type { ProposalOut } from "../../api/schema";
import { PRIMARY } from "../../layout/buttons";
import { Field, TextArea, TextInput } from "../../ui/Field";

const FIELD = "w-full rounded-control border border-border-2 bg-bg px-3 py-2 text-[13px]";

export interface Source {
  title: string;
  url: string;
  licence: string;
  excerpt: string;
  public: boolean;
}
export interface Candidate {
  url: string;
  provider: string;
  covers: string;
  licence: string;
}
export interface Asked {
  instruction: string;
  source: Source;
  candidate: Candidate;
}

export function AskForm({
  kind,
  may,
  asking,
  onAsk,
}: {
  kind: ProposalOut["kind"];
  /** Nothing stands in the way: the draft is current, nothing is being asked or drafted. */
  may: boolean;
  /** Its own request is in flight: the button says so. */
  asking: boolean;
  onAsk: (asked: Asked) => void;
}) {
  const [instruction, setInstruction] = useState("");
  const [source, setSource] = useState<Source>({
    title: "",
    url: "",
    licence: "",
    excerpt: "",
    public: false,
  });
  const [candidate, setCandidate] = useState<Candidate>({
    url: "",
    provider: "",
    covers: "",
    licence: "",
  });
  return (
    <>
      <Field label="What should change?" className="text-[13px]">
        <TextArea
          className={FIELD}
          value={instruction}
          onChange={(e) => setInstruction(e.target.value)}
        />
      </Field>
      <details>
        <summary className="cursor-pointer text-[13px] text-sel">
          Supply a source or teaching note
        </summary>
        <div className="mt-2 grid gap-2">
          {(["title", "url", "licence", "excerpt"] as const).map((key) => (
            <Field key={key} label={<>Source {key}</>} className="text-[12px]">
              <TextArea
                className={FIELD}
                value={source[key]}
                onChange={(e) => setSource({ ...source, [key]: e.target.value })}
              />
            </Field>
          ))}
          <label className="text-[12px]">
            <input
              type="checkbox"
              checked={source.public}
              onChange={(e) => setSource({ ...source, public: e.target.checked })}
            />{" "}
            Publish the source reference (excerpt stays private)
          </label>
        </div>
      </details>
      {kind === "resource" && (
        <details>
          <summary className="cursor-pointer text-[13px] text-sel">
            Supply a resource candidate
          </summary>
          <p className="text-[12px] text-ink-2">
            Leave blank to choose from indexed resources. Only declared candidates can be selected.
          </p>
          {(["url", "provider", "covers", "licence"] as const).map((key) => (
            <Field key={key} label={<>Candidate {key}</>} className="text-[12px]">
              <TextInput
                className={FIELD}
                value={candidate[key]}
                onChange={(e) => setCandidate({ ...candidate, [key]: e.target.value })}
              />
            </Field>
          ))}
        </details>
      )}
      <div>
        <button
          className={PRIMARY}
          type="button"
          disabled={!may || !instruction.trim()}
          onClick={() => {
            if (may && instruction.trim()) onAsk({ instruction, source, candidate });
          }}
        >
          {asking ? "Asking…" : "Ask"}
        </button>
      </div>
    </>
  );
}
