import { screen } from "@testing-library/react";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { answering, renderAt, SIGNED_OUT } from "../test-kit.fixture";
import { SignInErrorPage } from "./SignInErrorPage";

afterEach(() => vi.unstubAllGlobals());

const page = (query: string) =>
  renderAt(`/sign-in/error${query}`, <Route path="/sign-in/error" element={<SignInErrorPage />} />);

describe("SignInErrorPage", () => {
  it("says why GitHub could not create an account", async () => {
    answering({ "GET /api/me": SIGNED_OUT });
    page("?error=signup_closed&error_process=login");
    expect(
      await screen.findByRole("heading", { name: "GitHub couldn’t create your account" }),
    ).toBeInTheDocument();
  });

  it("names any other reason, with a way back", async () => {
    answering({ "GET /api/me": SIGNED_OUT });
    page("?error=cancelled");
    expect(
      await screen.findByRole("heading", { name: "Signing in didn’t finish" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/cancelled/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to Sign in" })).toHaveAttribute(
      "href",
      "/sign-in",
    );
  });
});
