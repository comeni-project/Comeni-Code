// Settings (the WorkbenchSettings board, M4K.3): the node's fields, each saved when you leave it,
// with Verify's problem about a field under it; Discard at the foot, confirmed in place.

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { discardDraft } from "../../api/drafts";
import { draftMoved, useMe, useRegions } from "../../api/queries";
import { refusalOf } from "../../api/refusal";
import type { DraftNodeOut, DraftOut, Level, NewNodeIn, SetFields } from "../../api/schema";
import { LEVELS, LIMITS } from "../../api/vocabulary";
import { shownLevel } from "../../common/format";
import { SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { FieldLabel, FieldNotes, FieldScope, useFieldId } from "../../ui/Field";
import { CARD, HINT, INPUT, NOTE } from "../editing/bench";
import { fields } from "../editing/edits";
import { LeaveToSave } from "./LeaveToSave";
import { RequestNote } from "./Requests";
import { useLeaveEdit } from "./useLeaveEdit";
import { mayTakeBack } from "./who";

/** A node's own fields, as the API names them (part 8). */
type Name = keyof NewNodeIn;
/** The control's id, its description and validity, from its field (part 6, D3). */
interface Wired {
  id: string;
  "aria-describedby": string | undefined;
  "aria-invalid": boolean;
}
interface Controlled {
  wired: Wired;
  value: string;
  set: (value: string) => void;
  locked: boolean;
}
type Input = (props: Controlled) => ReactNode;

const SELECT = `${INPUT} px-2.5`;

export function SettingsTab({
  draft,
  node,
  editable,
}: {
  draft: DraftOut;
  node: DraftNodeOut;
  editable: boolean;
}) {
  const regions = useRegions().data ?? [{ id: node.region, name: node.region }];
  const one = (name: Name, label: string, input: Input, hint?: string) => (
    <SettingField
      draft={draft}
      name={name}
      label={label}
      saved={String(node[name])}
      locked={!editable}
      input={input}
      hint={hint}
    />
  );
  return (
    <>
      <RequestNote draftId={draft.public_id} keyNow="node" />
      <form className={CARD} onSubmit={(e) => e.preventDefault()}>
        <div className="flex items-baseline justify-between gap-3">
          <h2 className="text-[14.5px] font-semibold">The node</h2>
          <span className={HINT}>Each field saves when you leave it.</span>
        </div>
        {one("title", "Title", ({ wired, value, set, locked }) => (
          <input
            {...wired}
            value={value}
            disabled={locked}
            onChange={(e) => set(e.target.value)}
            className={INPUT}
          />
        ))}
        {one("claim", "Claim", ({ wired, value, set, locked }) => (
          <textarea
            {...wired}
            rows={2}
            value={value}
            disabled={locked}
            onChange={(e) => set(e.target.value)}
            className={`${INPUT} h-auto py-[9px] leading-[1.45]`}
          />
        ))}
        <div className="grid gap-3 sm:grid-cols-3">
          {one("region", "Region", ({ wired, value, set, locked }) => (
            <select
              {...wired}
              value={value}
              disabled={locked}
              onChange={(e) => set(e.target.value)}
              className={SELECT}
            >
              {regions.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
            </select>
          ))}
          {one(
            "level",
            "Level",
            ({ wired, value, set, locked }) => (
              <select
                {...wired}
                value={value}
                disabled={locked}
                onChange={(e) => set(e.target.value)}
                className={SELECT}
              >
                {LEVELS.map((level) => (
                  <option key={level} value={level}>
                    {shownLevel(level)}
                  </option>
                ))}
              </select>
            ),
            "Describes the node, never the learner.",
          )}
          {one(
            "minutes",
            "Minutes",
            ({ wired, value, set, locked }) => (
              <input
                {...wired}
                inputMode="numeric"
                value={value}
                disabled={locked}
                onChange={(e) => set(e.target.value)}
                className={INPUT}
              />
            ),
            `1 to ${LIMITS.minutes}.`,
          )}
        </div>
      </form>
      <Discard draft={draft} />
    </>
  );
}

/** What a field's edit sends: minutes as a number, the rest as typed. */
function change(name: Name, value: string): Omit<SetFields, "kind"> {
  if (name === "minutes") return { minutes: Number(value) };
  if (name === "level") return { level: value as Level };
  return { [name]: value };
}

/** A setting's control, given the id of the field it is in. */
function SettingControl({ input, ...given }: Omit<Controlled, "wired"> & { input: Input }) {
  const { id, describedBy, invalid } = useFieldId();
  return (
    <>
      {input({ wired: { id, "aria-describedby": describedBy, "aria-invalid": invalid }, ...given })}
    </>
  );
}

function SettingField(props: {
  draft: DraftOut;
  name: Name;
  label: string;
  saved: string;
  locked: boolean;
  input: Input;
  hint?: string | undefined;
}) {
  const { draft, name, label, saved, locked, input, hint } = props;
  const field = useLeaveEdit(draft.public_id, saved, (value) => fields(change(name, value)));
  const refusal = refusalOf(field.edit.error);
  const problems = [
    ...draft.problems.filter((p) => p.field === name).map((p) => p.text),
    ...(refusal === null ? [] : [refusal.sentence, ...refusal.problems.map((p) => p.text)]),
  ];
  return (
    <LeaveToSave onLeave={field.leave}>
      <FieldScope hint={hint} errors={problems}>
        <div className="flex flex-col gap-1.5">
          <FieldLabel className="text-[13px] font-medium">{label}</FieldLabel>
          <SettingControl input={input} value={field.shown} set={field.set} locked={locked} />
          <FieldNotes hintClassName={HINT} />
        </div>
      </FieldScope>
    </LeaveToSave>
  );
}

function Discard({ draft }: { draft: DraftOut }) {
  const client = useQueryClient();
  const may = mayTakeBack(useMe().data?.user, draft);
  const [asking, setAsking] = useState(false);
  const discard = useMutation({
    mutationFn: () => discardDraft(draft.public_id),
    onSuccess: (gone) => draftMoved(client, gone),
  });
  if (draft.state !== "open") return null;
  return (
    <section className={`${CARD} gap-2.5`}>
      <h2 className="text-[14.5px] font-semibold">Discard this draft</h2>
      <p className={NOTE}>
        The draft and its revisions stay in the log, but it cannot be reopened. To keep writing
        later, leave it open instead.
      </p>
      {asking ? (
        <div className="flex flex-wrap items-center gap-2.5 text-[13px]">
          <span className="text-open">Discard this draft? It cannot be reopened.</span>
          <button
            type="button"
            className={`${SECONDARY} text-open`}
            disabled={discard.isPending}
            onClick={() => discard.mutate()}
          >
            Discard
          </button>
          <button type="button" className={SECONDARY} onClick={() => setAsking(false)}>
            Cancel
          </button>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-2.5">
          {may && (
            <button
              type="button"
              className={`${SECONDARY} text-open`}
              onClick={() => setAsking(true)}
            >
              Discard this draft
            </button>
          )}
          <span className={HINT}>You, someone who saved it, or an operator.</span>
        </div>
      )}
      {discard.error !== null && <ErrorNotice error={discard.error} />}
    </section>
  );
}
