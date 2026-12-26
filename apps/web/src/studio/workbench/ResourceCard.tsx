// One resource, open (the WorkbenchResources board, M4K.3): every field Resource has, a video's
// id only for a video. Leaving a changed card sends the whole list with it in place.

import { useState } from "react";
import { refusalOf } from "../../api/refusal";
import type { Level, Resource } from "../../api/schema";
import { DISPLAYS, LEVELS, RESOURCE_KINDS } from "../../api/vocabulary";
import { shownLevel } from "../../common/format";
import { SECONDARY } from "../../layout/buttons";
import { Field, Select, TextInput } from "../../ui/Field";
import { CARD, HINT, INPUT } from "../editing/bench";
import { resources } from "../editing/edits";
import { RefusalNotice } from "../editing/RefusalNotice";
import { useDraftEdit } from "../editing/useDraftEdit";
import { useLeaveWarning } from "../editing/useLeaveWarning";
import { LeaveToSave } from "./LeaveToSave";

export const BLANK: Resource = {
  kind: "video",
  provider: "",
  url: "",
  video: "",
  part: "",
  covers: "",
  licence: "",
  display: "link",
  level: "introductory",
};

/** How a resource is named in its card: "Video · khan-academy". */
export const titleOf = (r: Resource) =>
  `${r.kind.charAt(0).toUpperCase()}${r.kind.slice(1)} · ${r.provider}`;

const blank = (r: Resource) =>
  [r.provider, r.url, r.covers, r.licence].every((v) => v.trim() === "");

export function ResourceCard(props: {
  draftId: string;
  list: Resource[];
  at: number | null;
  onClose: () => void;
  onRemove?: (() => void) | undefined;
  onReload: () => void;
}) {
  const { draftId, list, at, onClose, onRemove, onReload } = props;
  const initial = at === null ? BLANK : (list[at] as Resource);
  const [r, setR] = useState(initial);
  const edit = useDraftEdit(draftId);
  useLeaveWarning(JSON.stringify(r) !== JSON.stringify(initial));
  const put = <K extends keyof Resource>(key: K, value: Resource[K]) =>
    setR({ ...r, [key]: value });
  const leave = () => {
    if (edit.isPending) return;
    if (JSON.stringify(r) === JSON.stringify(initial) || (at === null && blank(r)))
      return onClose();
    const sent = {
      ...r,
      video: video ? (r.video ?? "") : "",
    };
    const next = at === null ? [...list, sent] : list.map((x, i) => (i === at ? sent : x));
    edit.mutate(resources(next), { onSuccess: onClose });
  };
  const video = r.kind === "video";
  const refusal = refusalOf(edit.error);
  return (
    <LeaveToSave onLeave={leave} className={CARD}>
      <legend className="float-left flex w-full items-center justify-between gap-3 p-0">
        <span className="text-[14.5px] font-semibold">
          {at === null ? "New resource" : titleOf(initial)}
        </span>
      </legend>
      <div className="grid gap-3 sm:grid-cols-3">
        <Choice
          label="Kind"
          value={r.kind}
          options={RESOURCE_KINDS}
          onChange={(v) => put("kind", v)}
        />
        <Text
          label="Provider"
          value={r.provider}
          onChange={(v) => put("provider", v)}
          hint="Its id in providers.yaml."
          mono
        />
        <Choice
          label="Display"
          value={r.display}
          options={DISPLAYS}
          onChange={(v) => put("display", v)}
          hint="Embed only where the provider allows."
        />
      </div>
      <Text label="URL" value={r.url} onChange={(v) => put("url", v)} mono />
      <div className="grid gap-3 sm:grid-cols-2">
        {video && (
          <Text
            label="Video id"
            value={r.video ?? ""}
            onChange={(v) => put("video", v)}
            hint="youtube:<id>"
            mono
          />
        )}
        <Text
          label={video ? "Part" : "Section"}
          value={r.part ?? ""}
          onChange={(v) => put("part", v)}
          hint={video ? "The minutes that cover this node." : "Such as §17.1, when not all of it."}
        />
      </div>
      <Text label="Covers" value={r.covers} onChange={(v) => put("covers", v)} />
      <div className="grid gap-3 sm:grid-cols-2">
        <Text label="Licence" value={r.licence} onChange={(v) => put("licence", v)} />
        <Choice
          label="Level"
          value={r.level}
          options={LEVELS}
          shown={shownLevel}
          onChange={(v) => put("level", v as Level)}
        />
      </div>
      {refusal !== null && (
        <RefusalNotice
          refusal={refusal}
          onReload={() => {
            edit.reset();
            onReload();
          }}
        />
      )}
      <div className="flex justify-end gap-2">
        {onRemove !== undefined && (
          <button type="button" className={SECONDARY} onClick={onRemove}>
            Remove
          </button>
        )}
        <button type="button" className={SECONDARY} disabled={edit.isPending} onClick={leave}>
          Done
        </button>
      </div>
    </LeaveToSave>
  );
}

function Text(props: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  hint?: string;
  mono?: boolean;
}) {
  return (
    <Field
      label={props.label}
      className="flex flex-col gap-1.5"
      labelClassName="text-[13px] font-medium"
      hint={props.hint}
      hintClassName={HINT}
    >
      <TextInput
        value={props.value}
        onChange={(e) => props.onChange(e.target.value)}
        className={`${INPUT} ${props.mono ? "font-mono text-[13px]" : ""}`}
      />
    </Field>
  );
}

function Choice<T extends string>(props: {
  label: string;
  value: string;
  options: readonly T[];
  onChange: (v: T) => void;
  shown?: (v: T) => string;
  hint?: string;
}) {
  const shown = props.shown ?? ((v: T) => v.charAt(0).toUpperCase() + v.slice(1));
  return (
    <div className="flex flex-col gap-1.5">
      <Field label={props.label} labelClassName="text-[13px] font-medium" className="contents">
        <Select
          value={props.value}
          onChange={(e) => props.onChange(e.target.value as T)}
          className={`${INPUT} px-2.5`}
        >
          {props.options.map((o) => (
            <option key={o} value={o}>
              {shown(o)}
            </option>
          ))}
        </Select>
      </Field>
      {props.hint !== undefined && <span className={HINT}>{props.hint}</span>}
    </div>
  );
}
