import { focusManager } from "@tanstack/react-query";
import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Notice } from "../api/schema";
import { leave } from "../layout/leave";
import {
  answering,
  NO_ANSWERS,
  onLearnersSite,
  renderAt,
  SIGNED_OUT,
  signedInAs,
} from "../test-kit.fixture";
import { StudioHome } from "./StudioHome";
import { StudioShell } from "./StudioShell";

vi.mock("../layout/leave", () => ({ leave: vi.fn() }));

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const studio = (path: string) =>
  renderAt(
    path,
    <Route path="/studio" element={<StudioShell />}>
      <Route index element={<StudioHome />} />
      <Route path="people" element={<h1>People page</h1>} />
      <Route path="tracks" element={<h1>Tracks page</h1>} />
      <Route path="drafts/:id" element={<h1>Workbench</h1>} />
      <Route path="drafts/:id/figures/:stem" element={<h1>Composer</h1>} />
    </Route>,
  );

describe("StudioShell", () => {
  it("collapses the rail on the figure composer, a page for focused work (M6CO.1)", async () => {
    answering({ "GET /api/me": signedInAs("author") });
    studio("/studio/drafts/d-1/figures/flow");
    await screen.findByRole("heading", { name: "Composer" });
    const rail = screen.getByRole("navigation", { name: "Studio" });
    expect(rail).toHaveAttribute("data-collapsed", "true");
    expect(screen.getByRole("link", { name: "Drafts" })).toBeInTheDocument();
  });

  it("keeps the rail open on the workbench", async () => {
    answering({ "GET /api/me": signedInAs("author") });
    studio("/studio/drafts/d-1");
    await screen.findByRole("heading", { name: "Workbench" });
    expect(screen.getByRole("navigation", { name: "Studio" })).toHaveAttribute(
      "data-collapsed",
      "false",
    );
  });

  it("tells an operator what needs them, with where to read more", async () => {
    answering({
      "GET /api/me": signedInAs("operator"),
      "GET /api/studio/notices": {
        body: [
          { says: "Release 9 is out; this site runs release 7.", link: "https://x.example/9" },
          { says: "No newer content could be asked for since 3 January.", link: null },
        ] satisfies Notice[],
      },
    });
    studio("/studio/people");
    const told = await screen.findByRole("list", { name: "What needs you" });
    expect(within(told).getAllByRole("listitem")).toHaveLength(2);
    expect(within(told).getByRole("link", { name: "What changed" })).toHaveAttribute(
      "href",
      "https://x.example/9",
    );
  });

  it("shows nothing when nothing does", async () => {
    answering({
      "GET /api/me": signedInAs("operator"),
      "GET /api/studio/notices": { body: [] },
    });
    studio("/studio/people");
    await screen.findByText("People page");
    expect(screen.queryByRole("list", { name: "What needs you" })).toBeNull();
  });

  it("does not ask for a reviewer", async () => {
    const fake = answering({ "GET /api/me": signedInAs("reviewer") });
    studio("/studio/tracks");
    await screen.findByText("Tracks page");
    expect(fake.mock.calls.map(([url]) => url)).not.toContain("/api/studio/notices");
  });

  it("sends the signed-out to Sign in, coming back here", async () => {
    answering({ "GET /api/me": SIGNED_OUT });
    studio("/studio/people");
    expect(await screen.findByTestId("where")).toHaveTextContent(
      "/sign-in?next=%2Fstudio%2Fpeople",
    );
  });

  it("tells a member without a role that Studio is for the team", async () => {
    answering({ "GET /api/me": signedInAs("") });
    studio("/studio");
    expect(
      await screen.findByRole("heading", { name: "Studio is for the team" }),
    ).toBeInTheDocument();
  });

  it("says lessons are written elsewhere on a page a learners' site does not have", async () => {
    answering({ "GET /api/me": onLearnersSite(signedInAs("operator")) });
    studio("/studio/drafts/d-1");
    expect(
      await screen.findByRole("heading", { name: "Lessons are written on another site" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Workbench")).toBeNull();
    const rail = screen.getByRole("navigation", { name: "Studio" });
    expect(rail).toHaveTextContent(/^TracksAISettingsPeople$/);
  });

  it("opens a learners' site's Studio on Tracks, and tells an author there is nothing", async () => {
    answering({ "GET /api/me": onLearnersSite(signedInAs("reviewer")) });
    const { unmount } = studio("/studio");
    expect(await screen.findByRole("heading", { name: "Tracks page" })).toBeInTheDocument();
    unmount();
    answering({ "GET /api/me": onLearnersSite(signedInAs("author")) });
    studio("/studio");
    expect(
      await screen.findByRole("heading", { name: "Lessons are written on another site" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Studio" })).toBeNull();
  });

  it("names the role a page needs", async () => {
    answering({ "GET /api/me": signedInAs("author") });
    studio("/studio/people");
    expect(await screen.findByText("This page needs the operator role.")).toBeInTheDocument();
    expect(screen.queryByText("People page")).toBeNull();
  });

  it("shows the page to a member who can open it, with its rail entry", async () => {
    answering({ "GET /api/me": signedInAs("operator") });
    studio("/studio/people");
    expect(await screen.findByText("People page")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "People" })).toHaveAttribute("aria-current", "page");
  });

  it("opens Drafts for an author", async () => {
    answering({ "GET /api/me": signedInAs("author") });
    studio("/studio");
    expect(await screen.findByTestId("where")).toHaveTextContent("/studio/drafts");
  });

  it("shows the API's sentence when it cannot say who you are", async () => {
    answering({ "GET /api/me": { status: 503, body: { detail: "The database is down." } } });
    studio("/studio/people");
    expect(await screen.findByText("The database is down.")).toBeInTheDocument();
    expect(screen.queryByTestId("where")).toBeNull();
  });

  it("signs out to Start, not to Sign in", async () => {
    let signedIn = true;
    answering({
      ...NO_ANSWERS,
      "GET /api/me": () => (signedIn ? signedInAs("operator") : SIGNED_OUT),
      "DELETE /_allauth/browser/v1/auth/session": () => {
        signedIn = false;
        return { status: 401, body: { status: 401 } };
      },
    });
    studio("/studio/people");
    await userEvent.click(await screen.findByRole("button", { name: "Account" }));
    await userEvent.click(screen.getByRole("menuitem", { name: "Sign out" }));
    await waitFor(() => expect(leave).toHaveBeenCalledWith("/"));
    expect(screen.queryByTestId("where")).toBeNull();
  });

  it("keeps the open page when asking again fails", async () => {
    let asked = 0;
    answering({
      "GET /api/me": () => {
        asked += 1;
        return asked === 1
          ? signedInAs("operator")
          : { status: 503, body: { detail: "The database is down." } };
      },
    });
    studio("/studio/people");
    expect(await screen.findByText("People page")).toBeInTheDocument();
    const later = Date.now() + 61_000; // past the 60s the app keeps an answer fresh
    vi.spyOn(Date, "now").mockReturnValue(later);
    act(() => {
      focusManager.setFocused(false);
      focusManager.setFocused(true);
    });
    await waitFor(() => expect(asked).toBe(2));
    expect(screen.getByText("People page")).toBeInTheDocument();
  });
});
