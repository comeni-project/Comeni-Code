import { act, screen } from "@testing-library/react";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { answering, renderAt, SIGNED_OUT } from "./test-kit.fixture";

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const CLOSED = { status: 503, body: { detail: "This site is being restored.", code: "CA0122" } };

describe("a site that is not open yet", () => {
  it("shows nothing else, and opens by itself", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    answering({ "GET /api/me": CLOSED });
    renderAt("/privacy", <Route path="*" element={<App />} />);
    expect(await screen.findByRole("heading", { name: "Back soon" })).toBeInTheDocument();
    answering({ "GET /api/me": SIGNED_OUT });
    await act(() => vi.advanceTimersByTimeAsync(31_000));
    expect(await screen.findByRole("heading", { name: "Privacy" })).toBeInTheDocument();
  });

  it("is not what a server that is down looks like", async () => {
    answering({ "GET /api/me": { status: 503, body: { detail: "No index.", code: "CA0001" } } });
    renderAt("/privacy", <Route path="*" element={<App />} />);
    expect(await screen.findByRole("heading", { name: "Privacy" })).toBeInTheDocument();
  });
});
