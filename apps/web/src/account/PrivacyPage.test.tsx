import { screen } from "@testing-library/react";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { HealthOut } from "../api/schema";
import { answering, onLearnersSite, renderAt, SIGNED_OUT } from "../test-kit.fixture";
import { PrivacyPage } from "./PrivacyPage";
import { SignInPage } from "./SignInPage";

afterEach(() => vi.unstubAllGlobals());

const CONFIG = "GET /_allauth/browser/v1/config";
const providers = (...ids: string[]) => ({
  body: { data: { socialaccount: { providers: ids.map((id) => ({ id, name: id, flows: [] })) } } },
});
const health = (ai: "configured" | "not configured") => ({
  body: { status: "ok", checks: [], ai } satisfies HealthOut,
});
const open = () => renderAt("/privacy", <Route path="/privacy" element={<PrivacyPage />} />);

describe("the privacy page", () => {
  it("names who runs the site, and what this one does", async () => {
    const me = onLearnersSite(SIGNED_OUT);
    const body = me.body as { site: object };
    answering({
      "GET /api/me": {
        body: { ...body, site: { ...body.site, run_by: "Genomics Lab (a@b.org)" } },
      },
      [CONFIG]: providers("github"),
      "GET /api/health": health("configured"),
    });
    open();
    expect(await screen.findByText(/run by Genomics Lab \(a@b.org\)/)).toBeInTheDocument();
    expect(await screen.findByText(/go to an AI model/)).toBeInTheDocument();
    expect(await screen.findByText(/sign in with GitHub/)).toBeInTheDocument();
    expect(screen.queryByText("Asking for a topic")).toBeNull();
  });

  it("does not mention what a site does not do", async () => {
    answering({
      "GET /api/me": SIGNED_OUT,
      [CONFIG]: providers(),
      "GET /api/health": health("not configured"),
    });
    open();
    expect(await screen.findByText("Asking for a topic")).toBeInTheDocument();
    expect(screen.queryByText(/AI model/)).toBeNull();
    expect(screen.queryByText(/GitHub/)).toBeNull();
  });

  it("does not leave out what it could not ask", async () => {
    answering({
      "GET /api/me": SIGNED_OUT,
      [CONFIG]: { status: 503, body: {} },
      "GET /api/health": { status: 500, body: {} },
    });
    open();
    expect(await screen.findByText(/go to an AI model/)).toBeInTheDocument();
    expect(await screen.findByText(/sign in with GitHub/)).toBeInTheDocument();
  });

  it("is one link from every page that asks for an address", async () => {
    answering({ "GET /api/me": SIGNED_OUT, [CONFIG]: providers() });
    renderAt("/sign-in", <Route path="/sign-in" element={<SignInPage />} />);
    expect(await screen.findByRole("link", { name: "Privacy" })).toHaveAttribute(
      "href",
      "/privacy",
    );
  });
});
