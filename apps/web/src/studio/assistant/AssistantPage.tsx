// The assistant (M5.5): a conversation about one open draft, started from the drafts or reopened.
import { useMutation } from "@tanstack/react-query";
import { useSearchParams } from "react-router";
import { createAssistantSession } from "../../api/assistant";
import { useAssistantSessions, useDrafts } from "../../api/queries";
import type { AssistantSessionListOut } from "../../api/schema";
import { SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { Conversation } from "./Conversation";

function SessionList({
  sessions,
  selected,
  onChoose,
}: {
  sessions: AssistantSessionListOut[];
  selected: string;
  onChoose: (id: string) => void;
}) {
  if (sessions.length === 0) return null;
  return (
    <section aria-label="Recent conversations" className="flex flex-col gap-2">
      <h2 className="text-[13px] font-semibold">Recent conversations</h2>
      <ul className="flex flex-col gap-1.5">
        {sessions.map((session) => (
          <li key={session.public_id}>
            <button
              type="button"
              // own control: a list of chats to pick from
              aria-pressed={selected === session.public_id}
              onClick={() => onChoose(session.public_id)}
              className={`w-full rounded-control border px-3 py-2 text-left text-[13px] ${
                selected === session.public_id
                  ? "border-sel bg-sel-soft"
                  : "border-border bg-surface hover:border-sel"
              }`}
            >
              {session.node_id} · {session.turn_count} {session.turn_count === 1 ? "turn" : "turns"}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function AssistantPage() {
  const [params, setParams] = useSearchParams();
  const sessionId = params.get("session") ?? "";
  const drafts = useDrafts("open");
  const sessions = useAssistantSessions();
  // Starting is a mutation; while it runs, the draft it opens says so (its variables).
  const start = useMutation({
    mutationFn: createAssistantSession,
    onSuccess: (session) => setParams({ session: session.public_id }),
  });
  const creating = start.isPending ? start.variables : null;

  return (
    <>
      <header className="flex flex-col gap-1">
        <h1 className="text-[26px] font-semibold tracking-[-0.02em]">Assistant</h1>
        <p className="text-[13.5px] text-ink-2">
          Discuss one open draft. The assistant can prepare block proposals; you decide what to
          keep.
        </p>
      </header>
      <div className="grid min-w-0 gap-5 xl:grid-cols-[280px_minmax(0,1fr)]">
        <aside className="flex flex-col gap-5">
          <section className="flex flex-col gap-2">
            <h2 className="text-[13px] font-semibold">Start with an open draft</h2>
            {drafts.isPending ? (
              <p className="text-[13px] text-ink-2">Loading drafts…</p>
            ) : drafts.isError ? (
              <ErrorNotice error={drafts.error} />
            ) : (drafts.data ?? []).length === 0 ? (
              <p className="text-[13px] text-ink-2">No open drafts yet.</p>
            ) : (
              <ul className="flex flex-col gap-1.5">
                {(drafts.data ?? []).map((draft) => (
                  <li key={draft.public_id}>
                    <button
                      type="button"
                      className={`${SECONDARY} w-full justify-start`}
                      disabled={creating !== null}
                      onClick={() => start.mutate(draft.public_id)}
                    >
                      {creating === draft.public_id
                        ? "Opening…"
                        : `${draft.node_id} · r${draft.revision}`}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
          {sessions.isError ? (
            <ErrorNotice error={sessions.error} />
          ) : (
            <SessionList
              sessions={sessions.data ?? []}
              selected={sessionId}
              onChoose={(id) => setParams({ session: id })}
            />
          )}
          {start.isError && <ErrorNotice error={start.error} />}
        </aside>
        {sessionId === "" ? (
          <section className="flex min-h-48 items-center justify-center rounded-panel border border-dashed border-border-2 p-6 text-center text-[14px] text-ink-2">
            Choose a draft or reopen a recent conversation.
          </section>
        ) : (
          <Conversation key={sessionId} sessionId={sessionId} />
        )}
      </div>
    </>
  );
}
