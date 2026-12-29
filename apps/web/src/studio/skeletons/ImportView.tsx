// One outline's proposals (S18): what was imported, each stub to map, and the mapped ones sent to
// Requests. Keyed by the import by its page, so a mapping or a selection never carries to another.
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { useLinkTargets } from "../../api/queries";
import type { SkeletonOut, StubMapping } from "../../api/schema";
import { sendSkeleton } from "../../api/skeletons";
import { PRIMARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { CONTROL } from "../../ui/classes";
import { Field, TextArea } from "../../ui/Field";
import { StubCard } from "./StubCard";

const FIELD = `w-full ${CONTROL}`;
const NEW: StubMapping = { action: "new", target: "" };

export function ImportView({
  made,
  onSent,
}: {
  made: SkeletonOut;
  onSent: (sent: SkeletonOut) => Promise<void> | void;
}) {
  const targets = useLinkTargets();
  const [note, setNote] = useState("");
  const [mappings, setMappings] = useState<Record<string, StubMapping>>({});
  const [selected, setSelected] = useState<string[]>([]);
  const mappingOf = (id: string) => mappings[id] ?? made.mappings[id] ?? NEW;
  const send = useMutation({
    mutationFn: () =>
      sendSkeleton(made.public_id, {
        version: made.version,
        mappings: Object.fromEntries(selected.map((id) => [id, mappingOf(id)])),
        note,
      }),
    onSuccess: async (sent) => {
      setSelected([]);
      await onSent(sent);
    },
  });
  return (
    <>
      {send.isError && <ErrorNotice error={send.error} />}
      <section className="rounded-panel border border-border bg-surface p-4">
        <h2 className="font-medium">
          {made.source_kind} · {made.source_version}
        </h2>
        <p className="text-sm">
          {made.licence} ·{" "}
          <a href={made.source_url} target="_blank" rel="noreferrer" className="text-sel">
            Source outline
          </a>
        </p>
        <p className="mt-2 text-sm">
          {made.state === "queued" || made.state === "running"
            ? "Proposing and scoring stubs…"
            : made.state}
        </p>
        {made.code && (
          <p className="text-sm text-open">
            Some generation or scoring was unavailable ({made.code}). Review the available proposals
            by hand.
          </p>
        )}
        <details className="mt-3">
          <summary className="cursor-pointer text-sm">Imported outline</summary>
          <p className="mt-2 whitespace-pre-wrap text-sm text-ink-2">{made.outline}</p>
        </details>
      </section>
      <ul className="flex flex-col gap-4">
        {made.result?.stubs.map((stub) => (
          <StubCard
            key={stub.id}
            stub={stub}
            made={made}
            mapping={mappingOf(stub.id)}
            picked={selected.includes(stub.id)}
            targets={targets.data ?? []}
            onPick={(picked) =>
              setSelected((ids) =>
                picked ? [...ids, stub.id] : ids.filter((id) => id !== stub.id),
              )
            }
            onMap={(mapping) => setMappings((values) => ({ ...values, [stub.id]: mapping }))}
          />
        ))}
      </ul>
      {made.state === "ready" && (
        <section className="flex flex-col gap-3 rounded-panel border border-border bg-surface p-5">
          <Field label="Mapping review note">
            <TextArea
              className={FIELD}
              rows={3}
              maxLength={4000}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
          </Field>
          <p className="text-xs text-ink-3">
            Include new prerequisites in the selection, or map them to existing nodes. Sending
            creates requested items; it does not accept them.
          </p>
          <button
            type="button"
            className={PRIMARY}
            disabled={send.isPending || selected.length === 0 || !note.trim()}
            onClick={() => send.mutate()}
          >
            Send {selected.length} selected to Requests
          </button>
        </section>
      )}
    </>
  );
}
