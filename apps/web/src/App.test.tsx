import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";

const renderAt = (path: string) =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );

afterEach(() => vi.unstubAllGlobals());

describe("App", () => {
  it("shows the Start page at /start, and at / to someone new", async () => {
    vi.stubGlobal("fetch", async () => new Response(JSON.stringify({ user: null })));
    const start = { level: 1, name: "What do you want to learn?" };
    const { unmount } = renderAt("/start");
    expect(screen.getByRole("heading", start)).toBeInTheDocument();
    unmount();
    renderAt("/");
    expect(await screen.findByRole("heading", start)).toBeInTheDocument();
  });

  it("leads /tracks to Explore", () => {
    vi.stubGlobal("fetch", () => new Promise(() => {}));
    renderAt("/tracks");
    expect(screen.getByRole("heading", { level: 1, name: "Explore" })).toBeInTheDocument();
  });

  it("shows the health page at /health", () => {
    vi.stubGlobal("fetch", () => new Promise(() => {}));
    renderAt("/health");
    expect(screen.getByRole("heading", { level: 1, name: "Health" })).toBeInTheDocument();
  });

  it("shows a node's page at /node/<id>", () => {
    vi.stubGlobal("fetch", () => new Promise(() => {}));
    renderAt("/node/de-bruijn-graphs");
    expect(screen.getByText("Loading the page…")).toBeInTheDocument();
  });

  it("shows the identity specimen at /identity", () => {
    renderAt("/identity");
    expect(
      screen.getByRole("heading", { level: 1, name: "Identity specimen" }),
    ).toBeInTheDocument();
  });

  it("says not found anywhere else, under the Comeni Code bar", () => {
    renderAt("/nowhere");
    expect(screen.getByText("Comeni Code")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Not found" })).toBeInTheDocument();
  });
});

describe("titles and focus (part 6, D2)", () => {
  it("names each page in the tab's title", async () => {
    vi.stubGlobal("fetch", () => new Promise(() => {}));
    renderAt("/explore");
    expect(document.title).toBe("Explore · Comeni Code");
  });

  it("moves focus to the new page's heading when a link is followed", async () => {
    vi.stubGlobal("fetch", () => new Promise(() => {}));
    renderAt("/health");
    expect(document.activeElement).toBe(document.body); // the first load leaves focus be
    await userEvent.click(screen.getByRole("link", { name: "Search" }));
    const heading = await screen.findByRole("heading", {
      level: 1,
      name: "What do you want to learn?",
    });
    await waitFor(() => expect(heading).toHaveFocus());
    expect(document.title).toBe("Start · Comeni Code");
  });
});
