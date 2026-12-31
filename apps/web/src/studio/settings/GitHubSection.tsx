// Connect GitHub (settings 1, S5 to S10): the App Studio lands lessons as. One an operator has, by
// its id and key file, or a new one made on GitHub, which sends them back here with a code.
import { type ReactNode, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import { queryKeys, useGitHub } from "../../api/queries";
import type { GitHubOut, NewAppOut } from "../../api/schema";
import {
  checkGitHub,
  linkGitHub,
  madeGitHubApp,
  newGitHubApp,
  unlinkGitHub,
} from "../../api/settings";
import { PRIMARY, SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { Field, TextInput } from "../../ui/Field";
import { Segmented } from "../../ui/Segmented";
import { INPUT, LABEL, LINK, PANEL, useChange } from "./parts";
import { Trouble } from "./Trouble";

const FIELD = "flex flex-col gap-1.5";
const SAYS = { off: "Not connected", waiting: "Needs a step", on: "Connected" } as const;

/** GitHub takes a new App only from a form the browser sends it. */
function sendToGitHub({ action, manifest }: NewAppOut) {
  const form = document.createElement("form");
  form.method = "post";
  form.action = action;
  const held = document.createElement("input");
  held.type = "hidden";
  held.name = "manifest";
  held.value = manifest;
  form.append(held);
  document.body.append(form);
  form.submit();
}

/** Where published lessons are shown it is there only for a kept App, whose key can always go. */
export function GitHubSection({ writing }: { writing: boolean }) {
  const github = useGitHub(true);
  const [params, setParams] = useSearchParams();
  const change = useChange<GitHubOut>(queryKeys.github);
  const { run, trouble, busy } = change;
  const [changing, setChanging] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const leave = async () => {
    await run(unlinkGitHub);
    setLeaving(false);
    setChanging(false);
  };

  // Back from GitHub: with a new App's code, taken once, or from installing it.
  const back = useRef(false);
  const code = params.get("code");
  const state = params.get("state");
  const installed = params.has("installed");
  useEffect(() => {
    if (back.current || (!installed && (code === null || state === null))) return;
    back.current = true;
    setParams({}, { replace: true });
    void run(() => (code !== null && state !== null ? madeGitHubApp(code, state) : checkGitHub()));
  }, [code, state, installed, run, setParams]);

  const now = github.data;
  if (!writing && (now === undefined || now.status === "off")) return null;
  return (
    <section className={PANEL} aria-labelledby="settings-github">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-0.5">
          <h2 id="settings-github" className="m-0 text-[15px] font-semibold">
            Lessons and GitHub
          </h2>
          <span className="text-[12.5px] text-ink-3">
            Approved lessons land in a GitHub repository, and this site shows what is there.
          </span>
        </div>
        {now !== undefined && (
          <span
            className={`rounded-pill px-2 py-0.5 text-[12px] font-medium ${
              now.status === "on"
                ? "bg-line-soft text-btn"
                : now.status === "waiting"
                  ? "bg-open-soft text-open"
                  : "border border-border-2 text-ink-2"
            }`}
          >
            {SAYS[now.status]}
          </span>
        )}
      </div>
      <Trouble says={trouble} />
      {github.isPending && <p className="m-0 text-[13.5px] text-ink-2">Loading…</p>}
      {github.isError && <ErrorNotice error={github.error} />}
      {now !== undefined && now.status !== "off" && (
        <Linked now={now}>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className={SECONDARY}
              disabled={busy}
              onClick={() => run(checkGitHub)}
            >
              {busy ? "Asking GitHub…" : "Check again"}
            </button>
            {!now.locked && (
              <>
                <button
                  type="button"
                  className={SECONDARY}
                  aria-expanded={changing}
                  onClick={() => setChanging(!changing)}
                >
                  {changing ? "Cancel" : "Change"}
                </button>
                <button type="button" className={SECONDARY} onClick={() => setLeaving(true)}>
                  Disconnect
                </button>
              </>
            )}
          </div>
          {leaving && (
            <div className="flex flex-wrap items-center gap-2 text-[13px]">
              <span>
                This forgets the App and its key here. It stays on GitHub, where you can delete it.
                Landings under way wait until you connect again.
              </span>
              <button type="button" className={SECONDARY} disabled={busy} onClick={leave}>
                Disconnect it
              </button>
              <button type="button" className={SECONDARY} onClick={() => setLeaving(false)}>
                Keep it
              </button>
            </div>
          )}
        </Linked>
      )}
      {now !== undefined && !now.locked && (now.status === "off" || changing) && (
        <Connect now={now} change={change} onDone={() => setChanging(false)} />
      )}
    </section>
  );
}

function Linked({ now, children }: { now: GitHubOut; children: ReactNode }) {
  return (
    <>
      <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-6 gap-y-1.5 text-[13.5px]">
        <dt className="text-ink-2">App</dt>
        <dd className="m-0">
          {now.page ? (
            <a href={now.page} target="_blank" rel="noreferrer" className={LINK}>
              {now.name}
            </a>
          ) : (
            now.app_id
          )}
        </dd>
        <dt className="text-ink-2">Repository</dt>
        <dd className="m-0">{now.repository}</dd>
        {now.fingerprint && (
          <>
            <dt className="text-ink-2">Key</dt>
            <dd className="m-0 break-all font-mono text-[12px]">{now.fingerprint}</dd>
          </>
        )}
      </dl>
      {now.locked && <p className="m-0 text-[12.5px] text-ink-3">Set in .env, so not here.</p>}
      {now.problems.length > 0 && (
        <ul className="m-0 flex list-none flex-col gap-2 p-0">
          {now.problems.map((problem) => (
            <li
              key={problem.says}
              className={`flex flex-col gap-0.5 rounded-control px-3 py-2 text-[13px] ${
                problem.stops ? "bg-open-soft" : "border border-border-2 bg-bg"
              }`}
            >
              <span>{problem.says}</span>
              <a href={problem.link} target="_blank" rel="noreferrer" className={LINK}>
                {problem.fix}
              </a>
            </li>
          ))}
        </ul>
      )}
      {children}
    </>
  );
}

type How = "have" | "new";

function Connect({
  now,
  change: { run, busy },
  onDone,
}: {
  now: GitHubOut;
  change: ReturnType<typeof useChange<GitHubOut>>;
  onDone: () => void;
}) {
  const [how, setHow] = useState<How>("have");
  const [repository, setRepository] = useState(now.repository);
  const [appId, setAppId] = useState(now.app_id ?? "");
  const [key, setKey] = useState<{ name: string; text: string } | null>(null);
  const ready =
    repository.trim() !== "" && (how === "new" || (appId.trim() !== "" && key !== null));

  const submit = async () => {
    if (how === "have") {
      const given = { app_id: appId, key: key?.text ?? "", repository };
      if ((await run(() => linkGitHub(given))) !== undefined) onDone();
      return;
    }
    await run(async () => {
      sendToGitHub(await newGitHubApp(repository));
      return now; // the page is on its way to GitHub
    });
  };
  return (
    <form
      className="flex max-w-2xl flex-col gap-4 border-t border-border pt-4"
      onSubmit={(event) => {
        event.preventDefault();
        void submit();
      }}
    >
      {now.status !== "on" && ( // a new App is not installed yet, so it never takes a working one's place
        <Segmented<How>
          label="How to connect"
          value={how}
          onChange={setHow}
          options={[
            { key: "have", label: "Use an App I have" },
            { key: "new", label: "Create one" },
          ]}
        />
      )}
      <Field label="Repository" className={FIELD} labelClassName={LABEL}>
        <TextInput
          value={repository}
          onChange={(event) => setRepository(event.target.value)}
          placeholder="owner/name"
          className={INPUT}
        />
      </Field>
      {how === "have" ? (
        <>
          <Field
            label="App ID"
            hint="The number at the top of the App's page on GitHub."
            className={FIELD}
            labelClassName={LABEL}
          >
            <TextInput
              value={appId}
              inputMode="numeric"
              onChange={(event) => setAppId(event.target.value)}
              className={INPUT}
            />
          </Field>
          <Field
            label="Private key"
            hint="The .pem file from Generate a private key, on the same page. It is kept encrypted."
            className={FIELD}
            labelClassName={LABEL}
          >
            <TextInput
              type="file"
              accept=".pem"
              onChange={async (event) => {
                const file = event.target.files?.[0];
                setKey(file === undefined ? null : { name: file.name, text: await file.text() });
              }}
              className="text-[13px] file:mr-3 file:cursor-pointer file:rounded-[9px] file:border file:border-solid file:border-border-2 file:bg-surface file:px-3.5 file:py-2 file:text-[13px] file:font-medium"
            />
          </Field>
        </>
      ) : (
        <p className="m-0 text-[13px] text-ink-2">
          GitHub opens with everything filled in. Confirm there, and you come back here for the last
          step: installing it on the repository.
        </p>
      )}
      <button type="submit" className={`${PRIMARY} self-start`} disabled={!ready || busy}>
        {how === "have" ? "Connect" : "Create on GitHub"}
      </button>
    </form>
  );
}
