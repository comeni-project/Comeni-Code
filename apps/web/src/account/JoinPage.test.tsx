import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { answering, renderAt, SIGNED_OUT, signedInAs } from "../test-kit.fixture";
import { JoinPage } from "./JoinPage";

afterEach(() => vi.unstubAllGlobals());

const routes = (
  <>
    <Route path="/join" element={<JoinPage />} />
    <Route path="/join/:token" element={<JoinPage />} />
  </>
);
const INVITE = { body: { email: "ada@example.org", role: "author" } };
const LEARNER = signedInAs("", "Ada");

describe("JoinPage", () => {
  it("leads to sign-up without an invite", async () => {
    answering({ "GET /api/me": SIGNED_OUT });
    renderAt("/join", routes);
    expect(await screen.findByTestId("where")).toHaveTextContent("/sign-up");
  });

  it("accepts for the account signed in with the invite's address, and lands in Studio", async () => {
    const fake = answering({
      "GET /api/me": LEARNER,
      "GET /api/invites/tok": INVITE,
      "POST /api/invites/tok/accept": signedInAs("author"),
    });
    renderAt("/join/tok", routes);
    expect(await screen.findByText(/Accepting adds the author role/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Accept" }));
    expect(await screen.findByTestId("where")).toHaveTextContent("/studio");
    expect(fake).toHaveBeenCalledWith(
      "/api/invites/tok/accept",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("matches the invite's address whatever its case", async () => {
    answering({
      "GET /api/me": LEARNER,
      "GET /api/invites/tok": { body: { email: "Ada@Example.org", role: "author" } },
    });
    renderAt("/join/tok", routes);
    expect(await screen.findByRole("button", { name: "Accept" })).toBeInTheDocument();
  });

  it("offers sign-out to an account with another address", async () => {
    answering({
      "GET /api/me": LEARNER,
      "GET /api/invites/tok": { body: { email: "grace@example.org", role: "author" } },
    });
    renderAt("/join/tok", routes);
    expect(await screen.findByText(/This invite is for another address/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign out" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Accept" })).not.toBeInTheDocument();
  });

  it("sends a signed-out visitor to sign in or sign up, and back to the invite", async () => {
    answering({ "GET /api/me": SIGNED_OUT, "GET /api/invites/tok": INVITE });
    renderAt("/join/tok", routes);
    const back = encodeURIComponent("/join/tok");
    const signIns = await screen.findAllByRole("link", { name: "Sign in" });
    for (const link of signIns) expect(link).toHaveAttribute("href", `/sign-in?next=${back}`);
    expect(screen.getByRole("link", { name: "Create an account" })).toHaveAttribute(
      "href",
      `/sign-up?next=${back}`,
    );
  });

  it("shows the API's sentence for a spent invite", async () => {
    answering({
      "GET /api/me": SIGNED_OUT,
      "GET /api/invites/old": {
        status: 410,
        body: { detail: "This invite has expired; ask for a new one.", code: "CA0104" },
      },
    });
    renderAt("/join/old", routes);
    expect(
      await screen.findByText("This invite has expired; ask for a new one."),
    ).toBeInTheDocument();
  });

  it("shows the API's sentence when accepting is refused", async () => {
    answering({
      "GET /api/me": LEARNER,
      "GET /api/invites/tok": INVITE,
      "POST /api/invites/tok/accept": {
        status: 410,
        body: { detail: "This invite has been used already.", code: "CA0106" },
      },
    });
    renderAt("/join/tok", routes);
    await userEvent.click(await screen.findByRole("button", { name: "Accept" }));
    expect(await screen.findByText("This invite has been used already.")).toBeInTheDocument();
  });
});
