// A decision on the chosen requests (S7): its reason, a merge target, a snooze time, and a region
// to assign; each button as the decision's rules allow it.
import type { RequestFacetsOut } from "../../api/schema";
import { PRIMARY, SECONDARY } from "../../layout/buttons";
import { CONTROL } from "../../ui/classes";
import { Field, Select, TextArea, TextInput } from "../../ui/Field";
import type { Action, Draft, mergeChoices, Ruled } from "./decision";

const WIDE = `${CONTROL} block w-full`;

export function DecisionPanel({
  count,
  snoozed,
  draft,
  set,
  may,
  busy,
  choices,
  regions,
  onDecide,
  onRegion,
}: {
  count: number;
  /** The queue shows snoozed requests: they may go back to triage. */
  snoozed: boolean;
  draft: Draft;
  set: (part: Partial<Draft>) => void;
  may: Record<Ruled, boolean>;
  busy: boolean;
  choices: ReturnType<typeof mergeChoices>;
  regions: RequestFacetsOut["regions"];
  onDecide: (action: Action) => void;
  onRegion: () => void;
}) {
  return (
    <>
      <h3 className="font-medium">Decide {count} selected</h3>
      <Field label="Reason" className="text-sm">
        <TextArea
          className={WIDE}
          maxLength={4000}
          value={draft.reason}
          onChange={(event) => set({ reason: event.target.value })}
        />
      </Field>
      <Field label="Merge into" className="text-sm">
        <Select
          className={WIDE}
          value={draft.target}
          onChange={(event) => set({ target: event.target.value })}
        >
          <option value="">Choose existing node or request</option>
          <optgroup label="Nodes">
            {choices.nodes.map((node) => (
              <option key={node.value} value={node.value}>
                {node.name}
              </option>
            ))}
          </optgroup>
          <optgroup label="Requests">
            {choices.requests.map((request) => (
              <option key={request.value} value={request.value}>
                {request.name}
              </option>
            ))}
          </optgroup>
        </Select>
      </Field>
      <Field label="Snooze until" className="text-sm">
        <TextInput
          className={WIDE}
          type="datetime-local"
          value={draft.until}
          onChange={(event) => set({ until: event.target.value })}
        />
      </Field>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          className={PRIMARY}
          disabled={!may.accept}
          onClick={() => onDecide("accept")}
        >
          Accept
        </button>
        <button
          type="button"
          className={SECONDARY}
          disabled={!may.merge}
          onClick={() => onDecide("merge")}
        >
          Merge
        </button>
        <button
          type="button"
          className={SECONDARY}
          disabled={!may.decline}
          onClick={() => onDecide("decline")}
        >
          Decline
        </button>
        <button
          type="button"
          className={SECONDARY}
          disabled={!may.snooze}
          onClick={() => onDecide("snooze")}
        >
          Snooze
        </button>
        {snoozed && (
          <button
            type="button"
            className={SECONDARY}
            disabled={busy}
            onClick={() => onDecide("resume")}
          >
            Return to triage
          </button>
        )}
      </div>
      <p className="text-xs text-ink-3">
        Shortcuts: 1 accept · 2 merge · 3 decline · H snooze. Required fields still apply.
      </p>
      <Field label="Assign region" className="text-sm">
        <Select
          className={WIDE}
          value={draft.region}
          onChange={(event) => set({ region: event.target.value })}
        >
          <option value="">No region</option>
          {regions.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </Select>
      </Field>
      <button type="button" className={SECONDARY} disabled={busy} onClick={onRegion}>
        Assign region
      </button>
    </>
  );
}
