import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { leave } from "../layout/leave";
import { entryOf } from "../learner/log";
import { learnerStore } from "../learner/shared";
import { answering, renderAt, signedInAs } from "../test-kit.fixture";
import { AccountPage } from "./AccountPage";

vi.mock("../layout/leave", () => ({ leave: vi.fn() }));

afterEach(() => {
  vi.unstubAllGlobals();
  vi.mocked(leave).mockClear();
});

const ACCOUNT = {
  name: "Ada",
  email: "ada@example.org",
  role: "",
  created_at: "2026-12-01T10:00:00Z",
  methods: ["password", "github"],
  last_link: null,
};
const page = () => renderAt("/account", <Route path="/account" element={<AccountPage />} />);

describe("AccountPage", () => {
  it("shows who made the last password link", async () => {
    const last_link = { at: "2026-12-02T10:00:00Z", by: "Op" };
    answering({
      "GET /api/me": signedInAs(""),
      "GET /api/account": { body: { ...ACCOUNT, last_link } },
    });
    page();
    expect(await screen.findByText(/Made by Op on/)).toBeInTheDocument();
  });

  it("shows the account, and renames it", async () => {
    const fake = answering({
      "GET /api/me": signedInAs(""),
      "GET /api/account": { body: ACCOUNT },
      "PATCH /api/account": { body: { ...ACCOUNT, name: "Ada L." } },
    });
    page();
    expect(await screen.findByText("ada@example.org")).toBeInTheDocument();
    expect(screen.getByText("Learner")).toBeInTheDocument();
    expect(screen.getByText("Password · GitHub")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Edit" }));
    const name = screen.getByLabelText("Name");
    await userEvent.clear(name);
    await userEvent.type(name, "Ada L.");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByText("Ada L.")).toBeInTheDocument();
    const [, init] = fake.mock.calls.find(([, i]) => i?.method === "PATCH") ?? [];
    expect(JSON.parse(String(init?.body))).toEqual({ name: "Ada L." });
  });

  it("downloads the data", async () => {
    answering({ "GET /api/me": signedInAs(""), "GET /api/account": { body: ACCOUNT } });
    page();
    expect(await screen.findByRole("link", { name: "Download my data" })).toHaveAttribute(
      "href",
      "/api/account/export",
    );
  });

  it("deletes after the password is given again, then leaves for Start", async () => {
    const fake = answering({
      "GET /api/me": signedInAs(""),
      "GET /api/account": { body: ACCOUNT },
      "POST /_allauth/browser/v1/auth/reauthenticate": { body: { status: 200 } },
      "POST /api/account/delete": { status: 204 },
    });
    page();
    await userEvent.click(await screen.findByRole("button", { name: "Delete account…" }));
    await userEvent.type(screen.getByLabelText("Password"), "correct horse battery");
    await userEvent.click(screen.getByRole("button", { name: "Delete my account" }));
    await vi.waitFor(() => expect(leave).toHaveBeenCalledWith("/"));
    const order = fake.mock.calls.map(([url]) => url);
    expect(order.indexOf("/_allauth/browser/v1/auth/reauthenticate")).toBeLessThan(
      order.indexOf("/api/account/delete"),
    );
  });

  it("deletes the account's evidence from this browser too (M8.2 D5)", async () => {
    const store = await learnerStore();
    const kept = { ...entryOf("tpm", { kind: "forgotten" }), owner: "u-1", sent: false };
    await store.add([kept]);
    answering({
      "GET /api/me": signedInAs(""),
      "GET /api/account": { body: ACCOUNT },
      "POST /_allauth/browser/v1/auth/reauthenticate": { body: { status: 200 } },
      "POST /api/account/delete": { status: 204 },
    });
    page();
    await userEvent.click(await screen.findByRole("button", { name: "Delete account…" }));
    await userEvent.type(screen.getByLabelText("Password"), "correct horse battery");
    await userEvent.click(screen.getByRole("button", { name: "Delete my account" }));
    await vi.waitFor(() => expect(leave).toHaveBeenCalledWith("/"));
    expect(await store.owned("u-1")).toEqual([]);
  });

  it("says why the last operator cannot delete", async () => {
    answering({
      "GET /api/me": signedInAs("operator"),
      "GET /api/account": { body: { ...ACCOUNT, role: "operator", methods: ["github"] } },
      "POST /api/account/delete": {
        status: 409,
        body: { detail: "Make someone else an operator first; Studio needs one.", code: "CA0108" },
      },
    });
    page();
    await userEvent.click(await screen.findByRole("button", { name: "Delete account…" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete my account" }));
    expect(
      await screen.findByText("Make someone else an operator first; Studio needs one."),
    ).toBeInTheDocument();
    expect(leave).not.toHaveBeenCalled();
  });
});

describe("AccountPage, for a GitHub-only account (final review)", () => {
  it("asks for a fresh GitHub sign-in when the last one is too old", async () => {
    answering({
      "GET /api/me": signedInAs(""),
      "GET /api/account": { body: { ...ACCOUNT, methods: ["github"] } },
      "POST /api/account/delete": {
        status: 403,
        body: { detail: "Sign in again to delete your account.", code: "CA0113" },
      },
    });
    const submitted = vi.spyOn(HTMLFormElement.prototype, "submit").mockImplementation(() => {});
    page();
    await userEvent.click(await screen.findByRole("button", { name: "Delete account…" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete my account" }));
    await userEvent.click(await screen.findByRole("button", { name: "Sign in with GitHub again" }));
    expect(submitted).toHaveBeenCalled();
    expect(
      document.querySelector("form[action$='/provider/redirect'] input[name=callback_url]"),
    ).toHaveValue("/account");
  });
});
