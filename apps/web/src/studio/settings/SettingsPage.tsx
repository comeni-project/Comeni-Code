// Settings (settings 1, S11): what an operator sets for this site, with no file and no restart. The
// API declares each setting and this page draws what it is sent, so it knows none by
// name but where the GitHub App stands, which is more than a setting.
import { Fragment } from "react";
import { Link } from "react-router";
import { useAuthoring, useSettings } from "../../api/queries";
import type { SettingsOut } from "../../api/schema";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { GitHubSection } from "./GitHubSection";
import { GroupSection } from "./GroupSection";
import { LINK, PANEL } from "./parts";
import { StepsLeft } from "./StepsLeft";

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
      {settings.isPending && <p className="text-[14px] text-ink-2">Loading the settings…</p>}
      {settings.isError && <ErrorNotice error={settings.error} />}
      {settings.data !== undefined && (
        <>
          <StepsLeft steps={settings.data.steps} />
          {settings.data.groups.map((group) => (
            <Fragment key={group.key}>
              <GroupSection group={group} />
              {group.key === "lessons" && <GitHubSection writing={authoring} />}
            </Fragment>
          ))}
          <InFiles files={settings.data.files} />
        </>
      )}
    </>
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
