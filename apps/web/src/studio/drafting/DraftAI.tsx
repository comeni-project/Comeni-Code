/** Proposals remain private working material until an explicit, revision-checked Keep. */
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { createProposal, discardProposal } from "../../api/drafting";
import { queryKeys, useDraft, useDraftProposal, useDraftProposals } from "../../api/queries";
import { refusalOf } from "../../api/refusal";
import type { CreateProposalIn, ProposalOut } from "../../api/schema";
import { SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { Field, Select } from "../../ui/Field";
import { follow, useAfterSaves, useDraftEdit } from "../editing/useDraftEdit";
import { blockRef, readItemRef, refText } from "../shared/refs";
import { type Asked, AskForm } from "./AskForm";
import { ProposalView } from "./ProposalView";
import { copyDigest, resolved } from "./proposal";

// What other pages take from here: the composer checks its copy, tests the resolution preview.
export { copyDigest, resolved } from "./proposal";

export type FigureUse = {
  proposal_id: string;
  copy_digest: string;
  resolutions: Record<string, unknown>;
};
type Props = {
  draftId: string;
  target: string;
  kind?: ProposalOut["kind"];
  copyText?: string;
  figureAt?: number;
  figureQuestion?: string;
  openProposal?: { id: string; revision: number };
  onUse?: (value: Record<string, unknown>, receipt: FigureUse) => void;
  disabled?: boolean;
};
const FIELD = "w-full rounded-control border border-border-2 bg-bg px-3 py-2 text-[13px]";
export function DraftAI(props: Props) {
  const [opened, setOpened] = useState<{
    revision: number;
    target: string;
    proposalId?: string;
  } | null>(() =>
    props.openProposal === undefined
      ? null
      : {
          revision: props.openProposal.revision,
          target: props.target,
          proposalId: props.openProposal.id,
        },
  );
  const after = useAfterSaves(props.draftId);
  return (
    <div className="min-w-0">
      {props.openProposal === undefined && (
        <button
          type="button"
          className={SECONDARY}
          disabled={props.disabled}
          onClick={() =>
            after((draft, landed) => {
              const ref = readItemRef(props.target);
              const at = ref?.kind === "block" ? follow(ref.at, landed) : undefined;
              if (at === null) return;
              setOpened({
                revision: draft.revision,
                target: at === undefined ? props.target : refText(blockRef(at)),
              });
            })
          }
        >
          {props.kind === "figure"
            ? "Ask AI"
            : props.kind === "resource"
              ? "Suggest a resource"
              : "Draft with AI"}
        </button>
      )}
      {opened && (
        <Panel
          key={`${opened.target}:${opened.revision}:${opened.proposalId ?? ""}`}
          {...props}
          target={opened.target}
          revision={opened.revision}
          initialIdentity={opened.proposalId}
          close={() => setOpened(null)}
        />
      )}
    </div>
  );
}
function Panel({
  draftId,
  target,
  revision,
  kind = "block",
  copyText,
  figureAt,
  figureQuestion,
  initialIdentity,
  onUse,
  close,
}: Props & { revision: number; initialIdentity?: string | undefined; close: () => void }) {
  const client = useQueryClient();
  const draft = useDraft(draftId);
  const history = useDraftProposals(draftId, target);
  const [identity, setIdentity] = useState<string | null>(initialIdentity ?? null);
  const poll = useDraftProposal(draftId, identity);
  const [resolutions, setResolutions] = useState<Record<string, unknown>>({});
  const [custom, setCustom] = useState<Record<string, string>>({});
  const edit = useDraftEdit(draftId);
  const proposal = poll.data;
  // Whether the composer's working copy changed since the proposal was asked from it: its digest,
  // worked out as a query of the copy rather than copied in by an effect (part 6, D6).
  // Asked only when there is a digest to compare; each copy's entry dropped once unused (a copy
  // changes every keystroke), the last answer kept while the next is worked out, so the warning
  // does not flicker (part 6b's review).
  const digest = useQuery({
    queryKey: queryKeys.copyDigest(copyText ?? ""),
    queryFn: () => copyDigest(copyText ?? ""),
    enabled: copyText !== undefined && Boolean(proposal?.copy_digest),
    staleTime: Number.POSITIVE_INFINITY,
    gcTime: 0,
    placeholderData: keepPreviousData,
  });
  const copyStale =
    copyText !== undefined &&
    Boolean(proposal?.copy_digest) &&
    digest.data !== undefined &&
    digest.data !== proposal?.copy_digest;
  const stale =
    draft.data?.revision !== revision ||
    (proposal !== undefined && proposal.base_revision !== draft.data?.revision);
  const remember = (value: ProposalOut) => {
    client.setQueryData(queryKeys.proposal(draftId, value.public_id), value);
    void client.invalidateQueries({ queryKey: queryKeys.proposals(draftId, target) });
  };
  // Each change is a mutation: its waiting and its refusal are React Query's (part 6, D6).
  const ask = useMutation({
    mutationFn: async ({ instruction, source, candidate }: Asked) => {
      const body: CreateProposalIn = {
        request_id: crypto.randomUUID(),
        based_on: revision,
        kind,
        target,
        instruction,
        sources: source.excerpt ? [{ id: "source-1", ...source }] : [],
        candidates:
          kind === "resource" && candidate.url
            ? [
                {
                  id: "candidate-1",
                  ...candidate,
                  level: draft.data?.node?.level ?? "introductory",
                  kind: "reading",
                  display: "link",
                  part: "",
                },
              ]
            : [],
        copy_text: copyText ?? null,
        copy_digest: copyText === undefined ? "" : await copyDigest(copyText),
        figure_at: figureAt ?? null,
        figure_question: figureQuestion ?? null,
      };
      return createProposal(draftId, body);
    },
    onSuccess: (value) => {
      remember(value);
      setIdentity(value.public_id);
      setResolutions({});
      setCustom({});
    },
  });
  const keep = useMutation({
    mutationFn: async () => {
      if (!proposal) return;
      const chosen = { ...resolutions };
      for (const [path, text] of Object.entries(custom)) chosen[path] = { value: JSON.parse(text) };
      if (onUse) {
        if (copyText === undefined || (await copyDigest(copyText)) !== proposal.copy_digest)
          throw new Error("The working copy changed. Ask again before using these data.");
        const value = resolved(proposal, chosen);
        onUse(value, {
          proposal_id: proposal.public_id,
          copy_digest: proposal.copy_digest,
          resolutions: chosen,
        });
      } else {
        await edit.mutateAsync({
          accept: {
            proposal: proposal.public_id,
            based_on: proposal.base_revision,
            resolutions: chosen,
          },
        });
        await client.invalidateQueries({
          queryKey: queryKeys.proposal(draftId, proposal.public_id),
        });
      }
    },
    onSuccess: close,
  });
  const discard = useMutation({
    mutationFn: (identity: string) => discardProposal(draftId, identity),
    onSuccess: remember,
  });
  // One change at a time, as the old guard kept it: while one is in flight nothing else starts,
  // and a ref holds a second click before the page has drawn the first as pending.
  const changes = [ask, keep, discard];
  const inFlight = useRef(false);
  const busy = changes.some((change) => change.isPending);
  const error = changes.find((change) => change.isError)?.error ?? null;
  const start = (change: (typeof changes)[number], run: () => Promise<unknown>) => {
    if (inFlight.current || busy) return;
    inFlight.current = true;
    for (const other of changes) if (other !== change) other.reset();
    void run()
      .catch(() => {}) // its error is the mutation's, shown below
      .finally(() => {
        inFlight.current = false;
      });
  };
  const complete =
    proposal?.conflicts.every(
      (c) => Object.hasOwn(resolutions, String(c.path)) || Object.hasOwn(custom, String(c.path)),
    ) ?? false;
  return (
    <section
      aria-label="AI drafting"
      className="my-3 flex flex-col gap-3 rounded-panel border border-border-2 bg-surface p-5 shadow-sm"
    >
      <header className="flex justify-between gap-3">
        <div>
          <h3 className="text-[17px] font-semibold">
            {kind === "figure"
              ? "Ask for figure data"
              : kind === "resource"
                ? "Suggest a resource"
                : "Draft with AI"}
          </h3>
          <p className="text-[12px] text-ink-2">
            Compare, edit and keep. AI origin stays visible through human review.
          </p>
        </div>
        <button className={SECONDARY} type="button" onClick={close}>
          Close
        </button>
      </header>
      {stale && (
        <p role="alert" className="text-open">
          The draft changed. Close this panel and reopen it before asking or keeping.
          <button
            type="button"
            className={SECONDARY}
            onClick={() => {
              void client.refetchQueries({ queryKey: queryKeys.draft(draftId), exact: true });
              close();
            }}
          >
            Reload draft
          </button>
        </p>
      )}
      <AskForm
        kind={kind}
        asking={ask.isPending}
        may={!busy && !stale && !["queued", "running"].includes(proposal?.state ?? "")}
        onAsk={(asked) => start(ask, () => ask.mutateAsync(asked))}
      />
      {history.isError && <ErrorNotice error={history.error} />}
      {(history.data?.length ?? 0) > 0 && (
        <Field label="Previous proposals" className="text-[12px]">
          <Select
            className={FIELD}
            value={identity ?? ""}
            onChange={(e) => {
              setIdentity(e.target.value || null);
              setResolutions({});
              setCustom({});
            }}
          >
            <option value="">Choose a proposal</option>
            {history.data?.map((p) => (
              <option key={p.public_id} value={p.public_id}>
                {p.state} · {p.instruction}
              </option>
            ))}
          </Select>
        </Field>
      )}
      {copyStale && (
        <p role="alert" className="text-open">
          The working copy changed. Ask again before using these data.
        </p>
      )}
      {poll.isError && <ErrorNotice error={poll.error} />}
      {proposal && (
        <ProposalView
          proposal={proposal}
          kind={kind}
          resolutions={resolutions}
          custom={custom}
          onChoose={(path, choice) => {
            setResolutions({ ...resolutions, [path]: { choice } });
            setCustom(Object.fromEntries(Object.entries(custom).filter(([k]) => k !== path)));
          }}
          onCustom={(path, text) => {
            setCustom({ ...custom, [path]: text });
            setResolutions(
              Object.fromEntries(Object.entries(resolutions).filter(([k]) => k !== path)),
            );
          }}
          canKeep={!stale && !copyStale && !busy && complete}
          using={onUse !== undefined}
          onKeep={() => {
            if (proposal && !stale && !copyStale) start(keep, () => keep.mutateAsync());
          }}
          busy={busy}
          onDiscard={() => start(discard, () => discard.mutateAsync(proposal.public_id))}
        />
      )}
      {error && <ErrorNotice error={error} />}
      {refusalOf(error)?.problems.map((problem) => (
        <p key={problem.text} className="text-[12px] text-open">
          {problem.code} {problem.message}
        </p>
      ))}
    </section>
  );
}
