// The Settings page and Connect GitHub (settings 1, S5 to S11).
import { cleanup, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StrictMode } from "react";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GitHubOut, GroupOut, OptionOut, SettingsOut } from "../../api/schema";
import { answering, renderAt, signedInAs } from "../../test-kit.fixture";
import { SettingsPage } from "./SettingsPage";

afterEach(() => vi.unstubAllGlobals());

const option = (key: string, label: string, more: Partial<OptionOut> = {}): OptionOut => ({
  key,
  label,
  help: "",
  kind: "text",
  choices: [],
  value: null,
  has_secret: false,
  ...more,
});
const MAIL: GroupOut = {
  key: "mail",
  title: "Mail",
  help: "For sign-up codes and password links.",
  note: null,
  locked: null,
  tries: "Send me a test",
  options: [
    option("mail.host", "Mail server", { value: "smtp.example.org" }),
    option("mail.security", "Protection", {
      kind: "pick",
      value: "starttls",
      choices: [
        { value: "starttls", label: "STARTTLS" },
        { value: "tls", label: "TLS" },
      ],
    }),
    option("mail.password", "Password", { kind: "secret", has_secret: true }),
  ],
};
const SETTINGS: SettingsOut = {
  groups: [{ ...MAIL, key: "lessons", title: "Lessons", tries: null, options: [] }, MAIL],
  files: [{ label: "Backups", value: "Not set up", variable: "CODE_BACKUPS" }],
  steps: [],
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
  const PUT = "/api/studio/settings/mail";

  it("keeps a group whole, and leaves out a password nobody typed", async () => {
    const asked = open(ON, { [`PUT ${PUT}`]: { body: SETTINGS } });
    const save = await screen.findByRole<HTMLButtonElement>("button", { name: "Save Mail" });
    expect(save.disabled).toBe(true);
    await userEvent.selectOptions(screen.getByLabelText("Protection"), "TLS");
    await userEvent.click(save);
    await waitFor(() =>
      expect(sent(asked, "PUT", PUT)).toEqual([
        { values: { "mail.host": "smtp.example.org", "mail.security": "tls" } },
      ]),
    );
  });

  it("sends a typed password once, and shows none after", async () => {
    const asked = open(ON, { [`PUT ${PUT}`]: { body: SETTINGS } });
    const password = await screen.findByLabelText<HTMLInputElement>("Password");
    expect(password.placeholder).toContain("Kept");
    await userEvent.type(password, "hunter2");
    await userEvent.click(screen.getByRole("button", { name: "Save Mail" }));
    await waitFor(() => expect(password.value).toBe(""));
    expect(sent(asked, "PUT", PUT)[0].values["mail.password"]).toBe("hunter2");
  });

  it("says why it was refused, and keeps what was typed", async () => {
    const no = { detail: "Enter the password again: it was for another one.", code: "CA0125" };
    open(ON, { [`PUT ${PUT}`]: { status: 422, body: no } });
    const host = await screen.findByLabelText<HTMLInputElement>("Mail server");
    await userEvent.type(host, ".uk");
    await userEvent.click(screen.getByRole("button", { name: "Save Mail" }));
    expect((await screen.findByRole("alert")).textContent).toContain("password again");
    expect(host.value).toBe("smtp.example.org.uk");
  });

  it("lists what is left to set up, while a needed step is left", async () => {
    const step = (says: string, done: boolean, needed: boolean, link: string | null) => ({
      says,
      done,
      needed,
      link,
    });
    const steps = [
      step("Say who runs this site", false, true, "/studio/settings#settings-site"),
      step("Set up backups", true, true, null),
      step("Connect a model", false, false, "/studio/ai"),
    ];
    open(ON, { "GET /api/studio/settings": { body: { ...SETTINGS, steps } } });
    const link = await screen.findByRole("link", { name: "Say who runs this site" });
    expect(link.getAttribute("href")).toBe("#settings-site");
    expect(screen.getByText("(done)")).toBeTruthy();
    expect(screen.getByText("if you want")).toBeTruthy();
    cleanup();
    const optional = { ...SETTINGS, steps: steps.slice(1) };
    open(ON, { "GET /api/studio/settings": { body: optional } });
    await screen.findByLabelText("Mail server");
    expect(screen.queryByText("Set up this site")).toBeNull();
  });

  it("sends a test of what is saved, and says how it went", async () => {
    open(ON, { [`POST ${PUT}/test`]: { body: { says: "Sent to ada@example.org." } } });
    const test = await screen.findByRole<HTMLButtonElement>("button", { name: "Send me a test" });
    await userEvent.click(test);
    expect((await screen.findByRole("status")).textContent).toBe("Sent to ada@example.org.");
    await userEvent.type(screen.getByLabelText("Mail server"), "x");
    expect(test.disabled).toBe(true);
  });

  it("forgets what the test said once a save goes well", async () => {
    const no = { detail: "The mail server refuses this user or password.", code: "CA0126" };
    open(ON, {
      [`POST ${PUT}/test`]: { status: 502, body: no },
      [`PUT ${PUT}`]: { body: SETTINGS },
    });
    await userEvent.click(await screen.findByRole("button", { name: "Send me a test" }));
    await screen.findByRole("alert");
    await userEvent.type(screen.getByLabelText("Password"), "right");
    await userEvent.click(screen.getByRole("button", { name: "Save Mail" }));
    await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
  });

  it("shows a group set in .env as locked, and what only files hold", async () => {
    const locked = { ...SETTINGS, groups: [{ ...MAIL, locked: "CODE_SMTP_HOST" }] };
    open(ON, { "GET /api/studio/settings": { body: locked } });
    const host = await screen.findByLabelText<HTMLInputElement>("Mail server");
    expect(host.readOnly).toBe(true);
    expect(screen.getByText("Set by CODE_SMTP_HOST in .env.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Save Mail" })).toBeNull();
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
