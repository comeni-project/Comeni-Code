import { act, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { type Answer, answering, onClosedSite, renderAt, SIGNED_OUT } from "../test-kit.fixture";
import { ForgotPasswordPage, SetPasswordPage } from "./SetPassword";

afterEach(() => vi.unstubAllGlobals());

const RESET = "/_allauth/browser/v1/auth/password/reset";
const ADAS: Answer = { body: { status: 200, data: { user: { email: "ada@example.org" } } } };
const DEAD: Answer = {
  status: 400,
  body: { status: 400, errors: [{ message: "The token was invalid.", param: "key" }] },
};

const Hash = () => <span data-testid="hash">{useLocation().hash}</span>;
const routes = (
  <>
    <Route path="/reset-password" element={<ForgotPasswordPage />} />
    <Route
      path="/set-password"
      element={
        <>
          <SetPasswordPage />
          <Hash />
        </>
      }
    />
  </>
);
const set = async (password: string) => {
  await userEvent.type(await screen.findByLabelText("New password"), password);
  await userEvent.click(screen.getByRole("button", { name: "Set the password" }));
};

describe("a password link", () => {
  it("says whose account it is, leaves the address bar, and sets the password", async () => {
    const fake = answering({
      "GET /api/me": SIGNED_OUT,
      [`GET ${RESET}`]: ADAS,
      [`POST ${RESET}`]: { status: 401, body: { status: 401 } },
    });
    renderAt("/set-password#1-abc-def", routes);
    expect(await screen.findByText("ada@example.org")).toBeInTheDocument();
    expect(screen.getByTestId("hash")).toBeEmptyDOMElement();
    await set("a long new password");
    expect(await screen.findByText("Your password is set")).toBeInTheDocument();
    const calls = fake.mock.calls.filter(([url]) => url === RESET);
    expect(calls[0]?.[1]?.headers).toMatchObject({ "X-Password-Reset-Key": "1-abc-def" });
    expect(calls[1]?.[1]?.body).toBe('{"key":"1-abc-def","password":"a long new password"}');
    expect(fake.mock.calls.some(([url]) => url.includes("1-abc-def"))).toBe(false);
  });

  it("is known to be dead before anything is typed", async () => {
    answering({ "GET /api/me": onClosedSite(SIGNED_OUT), [`GET ${RESET}`]: DEAD });
    renderAt("/set-password#old", routes);
    expect(await screen.findByText(/Ask whoever runs this site/)).toBeInTheDocument();
    expect(screen.queryByLabelText("New password")).toBeNull();
    expect(screen.queryByRole("link", { name: "Send a new link" })).toBeNull();
  });

  it("offers a new one where the site sends mail, and when none was given", async () => {
    answering({ "GET /api/me": SIGNED_OUT });
    renderAt("/set-password", routes);
    expect(await screen.findByRole("link", { name: "Send a new link" })).toBeInTheDocument();
  });

  it("may die while the password is typed", async () => {
    answering({ "GET /api/me": SIGNED_OUT, [`GET ${RESET}`]: ADAS, [`POST ${RESET}`]: DEAD });
    renderAt("/set-password#1-abc-def", routes);
    await set("a long new password");
    expect(await screen.findByText("This link no longer works")).toBeInTheDocument();
  });

  it("keeps the form when the password is refused", async () => {
    const short = { message: "This password is too short.", param: "password" };
    answering({
      "GET /api/me": SIGNED_OUT,
      [`GET ${RESET}`]: ADAS,
      [`POST ${RESET}`]: { status: 400, body: { status: 400, errors: [short] } },
    });
    renderAt("/set-password#1-abc-def", routes);
    await set("pw");
    expect(await screen.findByText(short.message)).toBeInTheDocument();
    expect(screen.getByLabelText("New password")).toBeInTheDocument();
  });
});

it("keeps the form when checking the link again fails", async () => {
  let asked = 0;
  answering({
    "GET /api/me": SIGNED_OUT,
    [`GET ${RESET}`]: () => (++asked === 1 ? ADAS : { status: 502 }),
  });
  const { client } = renderAt("/set-password#1-abc-def", routes);
  await userEvent.type(await screen.findByLabelText("New password"), "half a pass");
  await act(async () => {
    await client.refetchQueries({ queryKey: ["password-link"] });
    await new Promise((shown) => setTimeout(shown, 20)); // the page hears of it a moment later
  });
  expect(asked).toBeGreaterThan(1);
  expect(screen.getByLabelText("New password")).toHaveValue("half a pass");
});

describe("a forgotten password", () => {
  it("is mailed a link, and says the same whoever asked", async () => {
    answering({
      "GET /api/me": SIGNED_OUT,
      "POST /_allauth/browser/v1/auth/password/request": { body: { status: 200 } },
    });
    renderAt("/reset-password", routes);
    await userEvent.type(await screen.findByLabelText("Email"), "ada@example.org");
    await userEvent.click(screen.getByRole("button", { name: "Send a link" }));
    expect(await screen.findByText(/a link is on its way/)).toBeInTheDocument();
  });

  it("is the operator's to help with where the site sends no mail", async () => {
    answering({ "GET /api/me": onClosedSite(SIGNED_OUT) });
    renderAt("/reset-password", routes);
    expect(await screen.findByText(/Ask whoever runs this site/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Email")).toBeNull();
  });
});
