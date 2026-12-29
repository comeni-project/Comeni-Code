// What each member has on, and the chosen requests given to one (S8).
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { useWorkers } from "../../api/queries";
import type { WorkItemOut } from "../../api/schema";
import { assignWork, WORK } from "../../api/work";
import { SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { CONTROL } from "../../ui/classes";
import { Field, Select } from "../../ui/Field";

const WIDE = `${CONTROL} block w-full`;

export function TeamPanel({
  chosen,
  busy,
  onAssigned,
  onSettled,
}: {
  /** A change of the page's is under way: one runs at a time, as before. */
  busy: boolean;
  /** The requests chosen in the list, as they were read (their versions). */
  chosen: readonly WorkItemOut[];
  onAssigned: () => void;
  onSettled: () => unknown;
}) {
  const team = useWorkers();
  const [assignee, setAssignee] = useState("");
  const [role, setRole] = useState("writer");
  const assign = useMutation({
    mutationKey: WORK,
    mutationFn: () =>
      assignWork({
        items: chosen.map((row) => ({ identity: row.public_id, version: row.version })),
        assignee: assignee || null,
        role,
      }),
    onSuccess: onAssigned,
    onSettled,
  });
  return (
    <aside className="flex flex-col gap-4 rounded-panel border border-border bg-surface p-5">
      <h2 className="font-semibold">Team load</h2>
      {team.isError && <ErrorNotice error={team.error} />}
      {assign.isError && <ErrorNotice error={assign.error} />}
      <ul>
        {(team.data ?? []).map((person) => (
          <li key={person.public_id} className="py-2 text-sm">
            {person.name}
            <p className="text-xs text-ink-3">
              {person.writing} writing · {person.reviewing} reviewing
            </p>
          </li>
        ))}
      </ul>
      <Field label="Assignment role" className="text-sm">
        <Select
          className={WIDE}
          value={role}
          onChange={(event) => {
            setRole(event.target.value);
            setAssignee("");
          }}
        >
          <option value="writer">Writer</option>
          <option value="reviewer">Reviewer</option>
        </Select>
      </Field>
      <Field label="Assign selected" className="text-sm">
        <Select className={WIDE} value={assignee} onChange={(e) => setAssignee(e.target.value)}>
          <option value="">Unassigned</option>
          {(team.data ?? [])
            .filter((person) => role === "writer" || person.can_review)
            .map((person) => (
              <option key={person.public_id} value={person.public_id}>
                {person.name}
              </option>
            ))}
        </Select>
      </Field>
      <button
        type="button"
        className={SECONDARY}
        disabled={busy || chosen.length === 0}
        onClick={() => assign.mutate()}
      >
        Assign {chosen.length} selected
      </button>
    </aside>
  );
}
