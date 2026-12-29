// One conversation with the assistant about a draft (M5.5): its turns, the changes it proposed
// (each reviewed as a drafting proposal), and the next message.
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { sendAssistantTurn } from "../../api/assistant";
import { queryKeys, useAssistantSession, useDraft } from "../../api/queries";
import type { AssistantActionOut } from "../../api/schema";
import { PRIMARY, SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { Field, TextArea } from "../../ui/Field";
import { DraftAI } from "../drafting/DraftAI";

const FIELD = "w-full rounded-control border border-border-2 bg-bg px-3 py-2 text-[14px]";

function ProposalReview({ draftId, action }: { draftId: string; action: AssistantActionOut }) {
  const draft = useDraft(draftId);
  const [key, setKey] = useState(0);
  if (action.proposal_id === null || draft.data === undefined) return null;
  return (
    <div className="mt-2">
      <button type="button" className={SECONDARY} onClick={() => setKey((value) => value + 1)}>
        Review proposal
      </button>
      {key > 0 && (
        <DraftAI
          key={`${action.proposal_id}:${key}`}
          draftId={draftId}
          target={action.target}
          openProposal={{ id: action.proposal_id, revision: draft.data.revision }}
        />
      )}
    </div>
  );
}

function ActionCard({ draftId, action }: { draftId: string; action: AssistantActionOut }) {
  return (
    <li className="rounded-control border border-border bg-bg p-3">
      <p className="text-[12px] font-medium text-ink-3">
        Block {Number(action.target.slice(6)) + 1}
      </p>
      <p className="mt-1 text-[13.5px]">{action.instruction}</p>
      <p className="mt-2 text-[12px] text-ink-2">
        {action.proposal_state === "queued"
          ? "Waiting for the drafting worker…"
          : action.proposal_state === "running"
            ? "Preparing a proposal…"
            : (action.proposal_state ?? action.code)}
      </p>
      {action.detail && <p className="mt-1 text-[12px] text-open">{action.detail}</p>}
      <ProposalReview draftId={draftId} action={action} />
    </li>
  );
}

export function Conversation({ sessionId }: { sessionId: string }) {
  const client = useQueryClient();
  const session = useAssistantSession(sessionId);
  const [text, setText] = useState("");
  const draftId = session.data?.draft_id ?? "";
  // A turn is a mutation: its waiting and its refusal are React Query's (part 6, D6).
  const send = useMutation({
    mutationFn: (message: string) =>
      sendAssistantTurn(sessionId, { request_id: crypto.randomUUID(), text: message }),
    onSuccess: async (answer) => {
      client.setQueryData(queryKeys.assistantSession(sessionId), answer);
      await client.invalidateQueries({ queryKey: queryKeys.assistantSessions });
      setText("");
    },
  });
  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const message = text.trim();
    if (message !== "" && !send.isPending) send.mutate(message);
  }

  if (session.isPending) return <p className="text-[14px] text-ink-2">Opening conversation…</p>;
  if (session.isError) return <ErrorNotice error={session.error} />;
  if (session.data === undefined) return null;
  return (
    <section className="flex min-w-0 flex-col gap-4">
      <header>
        <h2 className="text-[17px] font-semibold">{session.data.node_id}</h2>
        <p className="text-[12px] text-ink-3">Draft revision {session.data.revision}</p>
      </header>
      <ol aria-label="Conversation" className="flex flex-col gap-3">
        {session.data.turns.map((turn) => (
          <li
            key={turn.number}
            className="flex flex-col gap-2 rounded-panel border border-border bg-surface p-4"
          >
            <p className="whitespace-pre-wrap text-[13.5px]">
              <span className="font-semibold">You · </span>
              {turn.user_text}
            </p>
            {turn.answer && (
              <p className="whitespace-pre-wrap text-[13.5px] text-ink-2">
                <span className="font-semibold text-ink">Assistant · </span>
                {turn.answer}
              </p>
            )}
            {turn.state === "running" && <p className="text-[12px] text-ink-3">Thinking…</p>}
            {turn.code && <p className="text-[12px] text-open">{turn.code}</p>}
            {turn.actions.length > 0 && (
              <ul aria-label="Proposed changes" className="mt-1 flex flex-col gap-2">
                {turn.actions.map((action) => (
                  <ActionCard key={action.number} draftId={draftId} action={action} />
                ))}
              </ul>
            )}
          </li>
        ))}
      </ol>
      {send.isError && <ErrorNotice error={send.error} />}
      <form
        onSubmit={onSubmit}
        className="flex flex-col gap-2 rounded-panel border border-border bg-surface p-4"
      >
        <Field label="Your message" labelClassName="text-[13px] font-medium" className="contents">
          <TextArea
            className={FIELD}
            maxLength={4000}
            rows={4}
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder="Ask for a change to this draft…"
          />
        </Field>
        <div className="flex items-center justify-between gap-3">
          <p className="text-[12px] text-ink-3">Proposals stay here until you keep them.</p>
          <button className={PRIMARY} type="submit" disabled={send.isPending || text.trim() === ""}>
            {send.isPending ? "Sending…" : "Send"}
          </button>
        </div>
      </form>
    </section>
  );
}
