import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { answering, onClosedSite, renderAt, SIGNED_OUT } from "../test-kit.fixture";
import { SignInErrorPage } from "./SignInErrorPage";
import { SignInPage } from "./SignInPage";
import { SignUpPage } from "./SignUpPage";

afterEach(() => vi.unstubAllGlobals());

const AUTH = "/_allauth/browser/v1/auth";
const CONFIG = {
  body: { data: { socialaccount: { providers: [{ id: "github", name: "GitHub" }] } } },
};
const VERIFY = {
  status: 401,
  body: {
    status: 401,
    data: { flows: [{ id: "verify_email", is_pending: true }] },
    meta: { is_authenticated: false },
  },
};
const page = (path = "/sign-up") =>
  renderAt(path, <Route path="/sign-up" element={<SignUpPage />} />);

async function fill() {
  await userEvent.type(await screen.findByLabelText("Email"), "ada@example.org");
  await userEvent.type(screen.getByLabelText("Password"), "correct horse battery");
}

describe("a site whose operator adds people", () => {
  const closed = {
    "GET /api/me": onClosedSite(SIGNED_OUT),
    "GET /_allauth/browser/v1/config": CONFIG,
  };

  it("says whom to ask, and offers no form and no GitHub", async () => {
    answering(closed);
    page();
    expect(await screen.findByRole("heading", { name: "Ask for an account" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Email")).toBeNull();
    expect(screen.queryByRole("button", { name: /GitHub/ })).toBeNull();
  });

  it("links nowhere to sign-up from Sign in", async () => {
    answering(closed);
    renderAt("/sign-in", <Route path="/sign-in" element={<SignInPage />} />);
    expect(await screen.findByRole("button", { name: "Continue with GitHub" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Create an account" })).toBeNull();
  });

  it("says why an unknown GitHub account was refused", async () => {
    answering(closed);
    renderAt(
      "/sign-in/error?error=signup_closed",
      <Route path="/sign-in/error" element={<SignInErrorPage />} />,
    );
    expect(await screen.findByText(/Ask them for an account/)).toBeInTheDocument();
    expect(screen.queryByText(/13 or older/)).toBeNull();
  });
});

describe("SignUpPage", () => {
  it("still offers the form when who is asking cannot be read", async () => {
    answering({ "GET /api/me": { status: 502 }, "GET /_allauth/browser/v1/config": CONFIG });
    page();
    expect(await screen.findByLabelText("Email")).toBeInTheDocument();
  });

  it("keeps GitHub waiting until the box is ticked, then records the confirmation first", async () => {
    const fake = answering({
      "GET /_allauth/browser/v1/config": CONFIG,
      "GET /api/me": SIGNED_OUT,
      "POST /api/account/age": { status: 204 },
    });
    const submitted = vi.spyOn(HTMLFormElement.prototype, "submit").mockImplementation(() => {});
    page();
    const github = await screen.findByRole("button", { name: "Continue with GitHub" });
    expect(github).toBeDisabled();
    await userEvent.click(screen.getByLabelText("I’m 13 or older"));
    await userEvent.click(github);
    expect(fake).toHaveBeenCalledWith(
      "/api/account/age",
      expect.objectContaining({ method: "POST" }),
    );
    expect(submitted).toHaveBeenCalled();
  });

  it("sends the box with the sign-up and shows the code step", async () => {
    const fake = answering({
      "GET /_allauth/browser/v1/config": CONFIG,
      "GET /api/me": SIGNED_OUT,
      [`POST ${AUTH}/signup`]: VERIFY,
    });
    page();
    await fill();
    await userEvent.click(screen.getByLabelText("I’m 13 or older"));
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("heading", { name: "Check your email" })).toBeInTheDocument();
    const [, init] = fake.mock.calls.find(([url]) => url === `${AUTH}/signup`) ?? [];
    expect(JSON.parse(String(init?.body))).toMatchObject({
      email: "ada@example.org",
      thirteen_or_older: true,
    });
  });

  it("says a refusal aloud and takes focus to the first field it names (D1)", async () => {
    answering({
      "GET /_allauth/browser/v1/config": CONFIG,
      "GET /api/me": SIGNED_OUT,
      [`POST ${AUTH}/signup`]: {
        status: 400,
        body: {
          status: 400,
          errors: [{ message: "Choose a longer password.", param: "password" }],
        },
      },
    });
    page();
    await fill();
    await userEvent.click(screen.getByLabelText("I’m 13 or older"));
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByText("Choose a longer password.")).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toHaveFocus();
  });

  it("moves focus once a refusal, never on arriving or while the field is typed in", async () => {
    answering({
      "GET /_allauth/browser/v1/config": CONFIG,
      "GET /api/me": SIGNED_OUT,
      [`POST ${AUTH}/signup`]: {
        status: 400,
        body: {
          status: 400,
          errors: [{ message: "Choose a longer password.", param: "password" }],
        },
      },
    });
    page();
    const email = await screen.findByLabelText("Email");
    expect(email).not.toHaveFocus(); // arriving moves nothing
    await fill();
    await userEvent.click(screen.getByLabelText("I’m 13 or older"));
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    await screen.findByText("Choose a longer password.");
    expect(screen.getByLabelText("Password")).toHaveFocus();
    await userEvent.click(email);
    await userEvent.type(email, "x"); // typing elsewhere keeps focus where the person put it
    expect(email).toHaveFocus();
  });

  it("marks the age box refused, says why beside it, and takes focus to it", async () => {
    answering({
      "GET /_allauth/browser/v1/config": CONFIG,
      "GET /api/me": SIGNED_OUT,
      [`POST ${AUTH}/signup`]: {
        status: 400,
        body: {
          status: 400,
          errors: [{ message: "Confirm you are 13 or older.", param: "thirteen_or_older" }],
        },
      },
    });
    page();
    await fill();
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    await screen.findByText("Confirm you are 13 or older.");
    const box = screen.getByLabelText("I’m 13 or older");
    expect(box).toHaveAttribute("aria-invalid", "true");
    expect(box).toHaveAccessibleDescription("Confirm you are 13 or older.");
    expect(box).toHaveFocus();
  });

  it("announces an error that is not a field's", async () => {
    answering({
      "GET /_allauth/browser/v1/config": CONFIG,
      "GET /api/me": SIGNED_OUT,
      [`POST ${AUTH}/signup`]: {
        status: 400,
        body: { status: 400, errors: [{ message: "Sign-up is closed." }] },
      },
    });
    page();
    await fill();
    await userEvent.click(screen.getByLabelText("I’m 13 or older"));
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    const said = await screen.findByText("Sign-up is closed.");
    expect(said.closest("[role='alert']")).not.toBeNull();
  });

  it("signs in with the right code and returns to next", async () => {
    answering({
      "GET /_allauth/browser/v1/config": CONFIG,
      "GET /api/me": SIGNED_OUT,
      [`POST ${AUTH}/signup`]: VERIFY,
      [`POST ${AUTH}/email/verify`]: { body: { status: 200 } },
    });
    page("/sign-up?next=%2Froute%3Fgoal%3Dsalmon");
    await fill();
    await userEvent.click(screen.getByLabelText("I’m 13 or older"));
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    await userEvent.type(await screen.findByLabelText("Code"), "482106");
    await userEvent.click(screen.getByRole("button", { name: "Confirm" }));
    expect(await screen.findByTestId("where")).toHaveTextContent("/route");
  });

  it("says plainly when a code is wrong or expired, and sends a new one", async () => {
    const fake = answering({
      "GET /_allauth/browser/v1/config": CONFIG,
      "GET /api/me": SIGNED_OUT,
      [`POST ${AUTH}/signup`]: VERIFY,
      [`POST ${AUTH}/email/verify`]: {
        status: 400,
        body: { status: 400, errors: [{ message: "Incorrect code.", param: "key" }] },
      },
      [`POST ${AUTH}/email/verify/resend`]: { body: { status: 200 } },
    });
    page();
    await fill();
    await userEvent.click(screen.getByLabelText("I’m 13 or older"));
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    await userEvent.type(await screen.findByLabelText("Code"), "000000");
    await userEvent.click(screen.getByRole("button", { name: "Confirm" }));
    expect(
      await screen.findByText(
        "That code doesn’t match, or it has expired. Try again or send a new one.",
      ),
    ).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Send a new code" }));
    expect(fake).toHaveBeenCalledWith(`${AUTH}/email/verify/resend`, expect.anything());
  });
});

describe("SignInPage, for an account not yet verified", () => {
  it("shows the code step", async () => {
    answering({
      "GET /_allauth/browser/v1/config": CONFIG,
      "GET /api/me": SIGNED_OUT,
      [`POST ${AUTH}/login`]: VERIFY,
    });
    renderAt("/sign-in", <Route path="/sign-in" element={<SignInPage />} />);
    await fill();
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("heading", { name: "Check your email" })).toBeInTheDocument();
  });

  it("offers to create an account", async () => {
    answering({ "GET /_allauth/browser/v1/config": CONFIG, "GET /api/me": SIGNED_OUT });
    renderAt("/sign-in", <Route path="/sign-in" element={<SignInPage />} />);
    expect(await screen.findByRole("link", { name: "Create an account" })).toHaveAttribute(
      "href",
      "/sign-up",
    );
  });
});

describe("SignInErrorPage, when GitHub sign-up was closed", () => {
  it("names why, and leads to sign-up", async () => {
    answering({ "GET /api/me": SIGNED_OUT });
    renderAt(
      "/sign-in/error?error=signup_closed",
      <Route path="/sign-in/error" element={<SignInErrorPage />} />,
    );
    expect(await screen.findByText(/tick “I’m 13 or older”/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to sign-up" })).toHaveAttribute(
      "href",
      "/sign-up",
    );
  });
});

describe("the code step, once allauth has ended it (final review)", () => {
  async function toCodeStep(extra: Record<string, unknown>) {
    answering({
      "GET /_allauth/browser/v1/config": CONFIG,
      "GET /api/me": SIGNED_OUT,
      [`POST ${AUTH}/signup`]: VERIFY,
      ...extra,
    });
    page();
    await fill();
    await userEvent.click(screen.getByLabelText("I’m 13 or older"));
    await userEvent.click(screen.getByRole("button", { name: "Create account" }));
    await screen.findByLabelText("Code");
  }

  it("leads back to sign-in when the code has expired or ran out of tries", async () => {
    await toCodeStep({
      [`POST ${AUTH}/email/verify`]: { status: 409, body: { status: 409 } },
    });
    await userEvent.type(screen.getByLabelText("Code"), "123456");
    await userEvent.click(screen.getByRole("button", { name: "Confirm" }));
    expect(
      await screen.findByText("This code has expired. Sign in again to get a new one."),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Sign in again" })).toHaveAttribute("href", "/sign-in");
  });

  it("says when a new code was asked for too soon", async () => {
    await toCodeStep({
      [`POST ${AUTH}/email/verify/resend`]: { status: 429, body: { status: 429 } },
    });
    await userEvent.click(screen.getByRole("button", { name: "Send a new code" }));
    expect(
      await screen.findByText("Too many tries; wait a few minutes and try again."),
    ).toBeInTheDocument();
  });
});
