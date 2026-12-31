// Settings (settings 1, S11): what an operator sets for this site, with no file and no restart. The
// API declares each setting and this page draws what it is sent, so it knows none by name.
import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { queryKeys, useAuthoring, useSettings } from "../../api/queries";
import type { OptionOut, SettingsOut } from "../../api/schema";
import { keepSetting } from "../../api/settings";
import { SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { Field, TextInput } from "../../ui/Field";
import { GitHubSection } from "./GitHubSection";
import { INPUT, LABEL, LINK, PANEL, useChange } from "./parts";
import { Trouble } from "./Trouble";

export function SettingsPage() {
  const settings = useSettings();
  const authoring = useAuthoring();
  return (
    <>
      <header className="flex flex-col gap-1">
        <h1 className="text-[26px] font-semibold tracking-[-0.02em]">Settings</h1>
        <p className="text-[13.5px] text-ink-2">
          For this whole site. A change applies at once. Models are on the{" "}
          <Link to="/studio/ai" className={LINK}>
            AI page
          </Link>
          .
        </p>
      </header>
      {authoring && <GitHubSection />}
      {settings.isPending && <p className="text-[14px] text-ink-2">Loading the settings…</p>}
      {settings.isError && <ErrorNotice error={settings.error} />}
      {settings.data !== undefined && (
        <>
          <section className={PANEL} aria-labelledby="settings-site">
            <h2 id="settings-site" className="m-0 text-[15px] font-semibold">
              This site
            </h2>
            {settings.data.options.map((option) => (
              <OptionRow key={option.key} option={option} />
            ))}
          </section>
          <InFiles files={settings.data.files} />
        </>
      )}
    </>
  );
}

function OptionRow({ option }: { option: OptionOut }) {
  const client = useQueryClient();
  const kept = option.value ?? "";
  const [value, setValue] = useState(kept);
  const { run, trouble, busy } = useChange<SettingsOut>(queryKeys.settings);
  const save = async () => {
    if (!(await run(() => keepSetting(option.key, value)))) return;
    setValue(value.trim());
    void client.invalidateQueries({ queryKey: queryKeys.me }); // every page reads the site's facts
  };
  return (
    <form
      className="flex max-w-2xl flex-col gap-2"
      onSubmit={(event) => {
        event.preventDefault();
        void save();
      }}
    >
      <Field
        label={option.label}
        hint={option.locked === null ? option.help : `Set by ${option.locked} in .env.`}
        className="flex flex-col gap-1.5"
        labelClassName={LABEL}
      >
        <span className="flex gap-2">
          <TextInput
            value={value}
            readOnly={option.locked !== null}
            onChange={(event) => setValue(event.target.value)}
            className={INPUT}
          />
          {option.locked === null && (
            <button
              type="submit"
              className={SECONDARY}
              disabled={busy || value.trim() === kept}
              aria-label={`Save ${option.label}`}
            >
              Save
            </button>
          )}
        </span>
      </Field>
      <Trouble says={trouble} />
    </form>
  );
}

/** Needed to start the site or to bring it back, so only a file can hold it. */
function InFiles({ files }: { files: SettingsOut["files"] }) {
  return (
    <section className={PANEL} aria-labelledby="settings-files">
      <div className="flex flex-col gap-0.5">
        <h2 id="settings-files" className="m-0 text-[15px] font-semibold">
          Set in files
        </h2>
        <span className="text-[12.5px] text-ink-3">
          Changed in <code>.env</code> on the server, then a restart.
        </span>
      </div>
      <dl className="m-0 grid grid-cols-[minmax(6rem,auto)_1fr_auto] gap-x-6 gap-y-2 text-[13.5px]">
        {files.map((file) => (
          <div key={file.variable} className="col-span-3 grid grid-cols-subgrid">
            <dt className="text-ink-2">{file.label}</dt>
            <dd className="m-0 min-w-0 break-words">{file.value}</dd>
            <dd className="m-0 font-mono text-[12px] text-ink-3">{file.variable}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
