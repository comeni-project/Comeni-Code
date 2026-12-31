// The Settings page and Connect GitHub (settings 1, S5 to S11).
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StrictMode } from "react";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GitHubOut, SettingsOut } from "../../api/schema";
import { answering, renderAt, signedInAs } from "../../test-kit.fixture";
import { SettingsPage } from "./SettingsPage";

afterEach(() => vi.unstubAllGlobals());

const SETTINGS: SettingsOut = {
  options: [
    {
      key: "site.run_by",
      label: "Who runs this site",
      help: "A name and how to reach them, as the privacy page shows it.",
      value: null,
      locked: null,
    },
  ],
  files: [{ label: "Backups", value: "Not set up", variable: "CODE_BACKUPS" }],
};
const OFF: GitHubOut = {
  status: "off",
  locked: false,
  app_id: null,
  name: null,
  page: null,
  fingerprint: null,
  repository: "ada/lessons",
  problems: [],
  checked_at: null,
};
const ON: GitHubOut = {
  ...OFF,
  status: "on",
  app_id: "123",
  name: "studio",
  page: "https://github.com/apps/studio",
  fingerprint: "SHA256:abc=",
};
const WAITING: GitHubOut = {
  ...ON,
  status: "waiting",
  problems: [
    {
      says: "studio is not installed on ada/lessons yet.",
      fix: "Install it on GitHub",
      link: "https://github.com/apps/studio/installations/new",
      stops: true,
    },
  ],
};

const open = (
  github: GitHubOut,
  more: Parameters<typeof answering>[0] = {},
  at = "/studio/settings",
) => {
  const asked = answering({
    "GET /api/me": signedInAs("operator"),
    "GET /api/studio/settings": { body: SETTINGS },
    "GET /api/studio/github": { body: github },
    ...more,
  });
  renderAt(
    at,
    <Route
      path="/studio/settings"
      element={
        <StrictMode>
          <SettingsPage />
        </StrictMode>
      }
    />,
  );
  return asked;
};

const sent = (asked: ReturnType<typeof answering>, method: string, url: string) =>
  asked.mock.calls
    .filter(([to, init]) => to === url && (init?.method ?? "GET") === method)
    .map(([, init]) => JSON.parse(String(init?.body ?? "null")));

describe("Settings", () => {
  it("keeps a setting", async () => {
    const [option] = SETTINGS.options;
    if (option === undefined) throw new Error("no setting");
    const after = { ...SETTINGS, options: [{ ...option, value: "A lab" }] };
    const asked = open(ON, { "PUT /api/studio/settings/site.run_by": { body: after } });
    await userEvent.type(await screen.findByLabelText("Who runs this site"), "A lab");
    await userEvent.click(screen.getByRole("button", { name: "Save Who runs this site" }));
    await waitFor(() =>
      expect(sent(asked, "PUT", "/api/studio/settings/site.run_by")).toEqual([{ value: "A lab" }]),
    );
  });

  it("shows one set in .env as locked, and what only files hold", async () => {
    const [option] = SETTINGS.options;
    if (option === undefined) throw new Error("no setting");
    const locked = { ...option, value: "Lab", locked: "CODE_RUN_BY" };
    open(ON, { "GET /api/studio/settings": { body: { ...SETTINGS, options: [locked] } } });
    const field = await screen.findByLabelText<HTMLInputElement>("Who runs this site");
    expect(field.readOnly).toBe(true);
    expect(screen.getByText("Set by CODE_RUN_BY in .env.")).toBeTruthy();
    expect(screen.getByText("CODE_BACKUPS")).toBeTruthy();
  });
});

describe("Connect GitHub", () => {
  it("connects an App by its id and its key file", async () => {
    const asked = open(OFF, { "PUT /api/studio/github": { body: ON } });
    await userEvent.type(await screen.findByLabelText("App ID"), "123");
    const connect = screen.getByRole<HTMLButtonElement>("button", { name: "Connect" });
    expect(connect.disabled).toBe(true);
    await userEvent.upload(screen.getByLabelText("Private key"), new File(["PEM"], "studio.pem"));
    await waitFor(() => expect(connect.disabled).toBe(false));
    await userEvent.click(connect);
    expect(await screen.findByText("Connected")).toBeTruthy();
    expect(sent(asked, "PUT", "/api/studio/github")).toEqual([
      { app_id: "123", key: "PEM", repository: "ada/lessons" },
    ]);
  });

  it("says why GitHub refused, and keeps what was typed", async () => {
    const no = { detail: "GitHub does not accept this key for App 123.", code: "CA0313" };
    open(OFF, { "PUT /api/studio/github": { status: 422, body: no } });
    const id = await screen.findByLabelText<HTMLInputElement>("App ID");
    await userEvent.type(id, "123");
    await userEvent.upload(screen.getByLabelText("Private key"), new File(["PEM"], "studio.pem"));
    await userEvent.click(screen.getByRole("button", { name: "Connect" }));
    expect((await screen.findByRole("alert")).textContent).toContain("does not accept this key");
    expect(id.value).toBe("123");
  });

  it("names the step that is missing, with its link, and asks again", async () => {
    open(WAITING, { "POST /api/studio/github/check": { body: ON } });
    const step = await screen.findByRole<HTMLAnchorElement>("link", {
      name: "Install it on GitHub",
    });
    expect(step.href).toBe("https://github.com/apps/studio/installations/new");
    await userEvent.click(screen.getByRole("button", { name: "Check again" }));
    expect(await screen.findByText("Connected")).toBeTruthy();
  });

  it("sends GitHub the form for a new App", async () => {
    const submit = vi.spyOn(HTMLFormElement.prototype, "submit").mockImplementation(() => {});
    const body = { action: "https://github.com/settings/apps/new?state=s", manifest: "{}" };
    open(OFF, { "POST /api/studio/github/new": { body } });
    await userEvent.click(await screen.findByRole("radio", { name: "Create one" }));
    await userEvent.click(screen.getByRole("button", { name: "Create on GitHub" }));
    await waitFor(() => expect(submit).toHaveBeenCalledTimes(1));
    const form = submit.mock.contexts[0] as HTMLFormElement;
    expect(form.action).toBe(body.action);
    expect(new FormData(form).get("manifest")).toBe("{}");
    form.remove();
    submit.mockRestore();
  });

  it("takes the code GitHub sends back once, and leaves it out of the address", async () => {
    const asked = open(
      OFF,
      { "POST /api/studio/github/made": { body: WAITING } },
      "/studio/settings?code=abc&state=s",
    );
    expect(await screen.findByText("Needs a step")).toBeTruthy();
    expect(sent(asked, "POST", "/api/studio/github/made")).toEqual([{ code: "abc", state: "s" }]);
  });

  it("checks again when the person comes back from installing it", async () => {
    const asked = open(
      WAITING,
      { "POST /api/studio/github/check": { body: ON } },
      "/studio/settings?installed=1&installation_id=999",
    );
    expect(await screen.findByText("Connected")).toBeTruthy();
    expect(sent(asked, "POST", "/api/studio/github/check")).toEqual([{}]);
  });

  it("disconnects only after it is said twice", async () => {
    const asked = open(ON, { "DELETE /api/studio/github": { body: OFF } });
    await userEvent.click(await screen.findByRole("button", { name: "Disconnect" }));
    expect(sent(asked, "DELETE", "/api/studio/github")).toEqual([]);
    await userEvent.click(screen.getByRole("button", { name: "Disconnect it" }));
    expect(await screen.findByText("Not connected")).toBeTruthy();
  });

  it("leaves an App set in .env alone", async () => {
    open({ ...ON, locked: true });
    expect(await screen.findByText("Set in .env, so not here.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Disconnect" })).toBeNull();
  });
});
