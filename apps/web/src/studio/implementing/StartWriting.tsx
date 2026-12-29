// A draft opened for an accepted request (S8): its node id, claim, region, level and minutes, from
// the request's stub. Keyed by the request by its page, so each starts from its own stub.
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { useRegions } from "../../api/queries";
import type { WorkItemOut } from "../../api/schema";
import { LEVELS, LIMITS } from "../../api/vocabulary";
import { startWork, WORK } from "../../api/work";
import { PRIMARY, SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { CONTROL } from "../../ui/classes";
import { Field, Select, TextArea, TextInput } from "../../ui/Field";

const WIDE = `${CONTROL} block w-full`;

export function StartWriting({
  opening,
  busy,
  onStarted,
  onSettled,
  onCancel,
}: {
  opening: WorkItemOut;
  /** A change of the page's is under way: one runs at a time, as before. */
  busy: boolean;
  /** Started: the form closes. */
  onStarted: () => void;
  /** Answered either way: a refusal may still have changed the work, so it is asked again. */
  onSettled: () => unknown;
  onCancel: () => void;
}) {
  const regions = useRegions();
  const [nodeId, setNodeId] = useState(opening.stub?.id ?? "");
  const [claim, setClaim] = useState(opening.stub?.claim ?? "");
  const [region, setRegion] = useState(opening.stub?.region ?? "");
  const [level, setLevel] = useState<string>(opening.stub?.level ?? "introductory");
  const [minutes, setMinutes] = useState(10);
  const start = useMutation({
    mutationKey: WORK,
    mutationFn: () =>
      startWork(opening.public_id, {
        version: opening.version,
        node_id: nodeId,
        claim,
        region,
        level,
        minutes,
      }),
    onSuccess: onStarted,
    onSettled,
  });
  return (
    <form
      aria-label="Start writing"
      className="flex max-w-xl flex-col gap-3 rounded-panel border border-border bg-surface p-5"
      onSubmit={(e) => {
        e.preventDefault();
        if (!busy) start.mutate();
      }}
    >
      <h2 className="font-semibold">Start writing · {opening.title}</h2>
      {start.isError && <ErrorNotice error={start.error} />}
      <Field label="Node id">
        <TextInput
          className={WIDE}
          required
          pattern="[a-z0-9]+(-[a-z0-9]+)*"
          maxLength={100}
          value={nodeId}
          onChange={(e) => setNodeId(e.target.value)}
        />
      </Field>
      <Field label="Claim">
        <TextArea
          className={WIDE}
          required
          maxLength={1000}
          value={claim}
          onChange={(e) => setClaim(e.target.value)}
        />
      </Field>
      <Field label="Region">
        <Select
          className={WIDE}
          required
          value={region}
          onChange={(e) => setRegion(e.target.value)}
        >
          <option value="">Choose a region</option>
          {(regions.data ?? []).map((r) => (
            <option key={r.id} value={r.id}>
              {r.name}
            </option>
          ))}
        </Select>
      </Field>
      {regions.isError && <ErrorNotice error={regions.error} />}
      <Field label="Level">
        <Select className={WIDE} value={level} onChange={(e) => setLevel(e.target.value)}>
          {LEVELS.map((value) => (
            <option key={value}>{value}</option>
          ))}
        </Select>
      </Field>
      <Field label="Minutes">
        <TextInput
          className={WIDE}
          type="number"
          min={1}
          max={LIMITS.minutes}
          value={minutes}
          onChange={(e) => setMinutes(Number(e.target.value))}
        />
      </Field>
      <div className="flex gap-3">
        <button type="submit" className={PRIMARY} disabled={busy}>
          Create draft
        </button>
        <button type="button" className={SECONDARY} disabled={busy} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}
