// The preview (M4K.1): the node drawn in the browser from the saved draft by the learner page's own
// Body, at desktop or phone width; it changes with each save and asks the API nothing.
import { useState } from "react";
import type { DraftNodeOut } from "../../api/schema";
import { Body } from "../../node/Body";
import { draftImageUrl } from "../../node/Picture";
import { Segmented } from "../../ui/Segmented";
import { Origin } from "../drafting/Origin";

export function PreviewPanel({
  node,
  draftId,
  reviewed = false,
}: {
  node: DraftNodeOut;
  draftId: string;
  reviewed?: boolean;
}) {
  const [phone, setPhone] = useState(false);
  return (
    <div className="flex flex-col gap-3">
      <Segmented
        label="Width"
        className="self-start"
        value={phone}
        onChange={setPhone}
        options={[
          { key: false, label: "Desktop" },
          { key: true, label: "Phone" },
        ]}
      />
      <div className="rounded-[10px] border border-border bg-bg">
        <NodePreview node={node} draftId={draftId} phone={phone} reviewed={reviewed} />
      </div>
      <p className="text-[12px] leading-[1.45] text-ink-3">
        Drawn in your browser from the saved draft; it changes with each save.
      </p>
    </div>
  );
}

/** The node as a learner reads it: its title, its claim and its body. */
export function NodePreview({
  node,
  draftId,
  phone = false,
  reviewed = false,
}: {
  node: DraftNodeOut;
  draftId: string;
  phone?: boolean;
  reviewed?: boolean;
}) {
  // The draft's own files, as Studio serves them (M6IM.3).
  const pictures = {
    records: node.images ?? [],
    url: (file: string) => draftImageUrl(draftId, file),
  };
  return (
    <div
      data-testid="preview"
      className={`mx-auto flex flex-col gap-3 px-[18px] py-4 ${phone ? "max-w-[390px]" : ""}`}
    >
      <p className="text-[24px] font-semibold tracking-[-0.02em]">{node.title}</p>
      <p className="rounded-[9px] border-[1.5px] border-ink bg-surface px-3 py-2.5 text-[14px] leading-[1.45]">
        {node.claim}
      </p>
      <Origin draftId={draftId} provenance={node.provenance} reviewed={reviewed} />
      <Body
        blocks={node.blocks}
        questions={node.questions}
        pictures={pictures}
        figures={node.figures ?? []}
        problem={node.problem ? { shown: node.problem } : undefined}
      />
    </div>
  );
}
