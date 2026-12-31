// One group of settings, as the API declares it (settings 2, P1 and P2): saved whole, locked whole.
// Each kind of setting is one control in CONTROLS; nothing here knows a setting by name.
import { useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { queryKeys } from "../../api/queries";
import type { GroupOut, OptionOut, SettingsOut } from "../../api/schema";
import { keepSettings, tryMail } from "../../api/settings";
import { SECONDARY } from "../../layout/buttons";
import { Field, Select, TextInput } from "../../ui/Field";
import { INPUT, LABEL, PANEL, useAsked, useChange } from "./parts";
import { Trouble } from "./Trouble";

interface Drawn {
  option: OptionOut;
  value: string;
  locked: boolean;
  onChange: (value: string) => void;
}

const CONTROLS: Record<OptionOut["kind"], (drawn: Drawn) => ReactNode> = {
  text: ({ value, locked, onChange }) => (
    <TextInput
      value={value}
      readOnly={locked}
      autoComplete="off"
      onChange={(event) => onChange(event.target.value)}
      className={INPUT}
    />
  ),
  secret: ({ option, value, locked, onChange }) => (
    <TextInput
      type="password"
      value={value}
      readOnly={locked}
      autoComplete="new-password"
      placeholder={option.has_secret ? "Kept. Type to replace it" : ""}
      onChange={(event) => onChange(event.target.value)}
      className={INPUT}
    />
  ),
  pick: ({ option, value, locked, onChange }) => (
    <Select
      value={value}
      disabled={locked}
      onChange={(event) => onChange(event.target.value)}
      className={INPUT}
    >
      {option.choices.map((choice) => (
        <option key={choice.value} value={choice.value}>
          {choice.label}
        </option>
      ))}
    </Select>
  ),
};

/** What each test is, by its group; the API says which group has one. */
const TESTS: Record<string, () => Promise<{ says: string }>> = { mail: tryMail };

const kept = (group: GroupOut) =>
  Object.fromEntries(group.options.map((option) => [option.key, option.value ?? ""]));

export function GroupSection({ group }: { group: GroupOut }) {
  const client = useQueryClient();
  const before = kept(group);
  // Only what was typed, so a change someone else made meanwhile is shown, and not undone.
  const [typed, setTyped] = useState<Record<string, string>>({});
  const values = { ...before, ...typed };
  const [said, setSaid] = useState<string | null>(null);
  const change = useChange<SettingsOut>(queryKeys.settings);
  const trying = useAsked();
  const locked = group.locked !== null;
  const changed = group.options.some((option) => values[option.key] !== before[option.key]);
  const id = `settings-${group.key}`;

  const save = async () => {
    setSaid(null);
    trying.clear();
    // A secret nobody typed is left out, which keeps it.
    const given = Object.fromEntries(
      group.options
        .filter((option) => option.kind !== "secret" || values[option.key] !== "")
        .map((option) => [option.key, values[option.key] ?? ""]),
    );
    const after = await change.run(() => keepSettings(group.key, given));
    if (after === undefined) return;
    setTyped({});
    void client.invalidateQueries({ queryKey: queryKeys.ai });
    void client.invalidateQueries({ queryKey: queryKeys.me }); // every page reads the site's facts
  };
  const test = async () => {
    const run = TESTS[group.key];
    if (run === undefined) return;
    setSaid(null);
    change.clear();
    const answer = await trying.ask(run);
    if (answer !== undefined) setSaid(answer.says);
  };

  return (
    <section className={PANEL} aria-labelledby={id}>
      <div className="flex flex-col gap-0.5">
        <h2 id={id} className="m-0 text-[15px] font-semibold">
          {group.title}
        </h2>
        {group.help !== "" && <span className="text-[12.5px] text-ink-3">{group.help}</span>}
        {group.note !== null && (
          <span className="break-words text-[12.5px] text-ink-3">{group.note}</span>
        )}
        {locked && <span className="text-[12.5px] text-ink-3">Set by {group.locked} in .env.</span>}
      </div>
      <form
        className="flex flex-col gap-4"
        onSubmit={(event) => {
          event.preventDefault();
          void save();
        }}
      >
        <div className="grid max-w-4xl gap-4 sm:grid-cols-2">
          {group.options.map((option) => (
            <Field
              key={option.key}
              label={option.label}
              hint={option.help === "" ? undefined : option.help}
              className="flex flex-col gap-1.5"
              labelClassName={LABEL}
            >
              {CONTROLS[option.kind]({
                option,
                value: values[option.key] ?? "",
                locked,
                onChange: (value) => setTyped({ ...typed, [option.key]: value }),
              })}
            </Field>
          ))}
        </div>
        <Trouble says={change.trouble ?? trying.trouble} />
        {said !== null && (
          <p role="status" className="m-0 text-[13px] text-ink-2">
            {said}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          {!locked && (
            <button
              type="submit"
              className={SECONDARY}
              disabled={change.busy || !changed}
              aria-label={`Save ${group.title}`}
            >
              Save
            </button>
          )}
          {group.tries !== null && (
            <button
              type="button"
              className={SECONDARY}
              disabled={trying.busy || changed}
              title={changed ? "Save first" : undefined}
              onClick={test}
            >
              {trying.busy ? "Asking…" : group.tries}
            </button>
          )}
        </div>
      </form>
    </section>
  );
}
