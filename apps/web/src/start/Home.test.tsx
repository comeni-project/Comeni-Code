import { screen, waitFor } from "@testing-library/react";
import { Route } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { type Event, entryOf } from "../learner/log";
import { learnerStore } from "../learner/shared";
import { EvidenceSync } from "../learner/useEvidence";
import { SALMON } from "../route/salmon.fixture";
import { answering, renderAt, SIGNED_OUT, signedInAs } from "../test-kit.fixture";
import { Home } from "./Home";

const page = (
  <>
    <EvidenceSync />
    <Home />
  </>
);
const at = (path: string) => renderAt(path, <Route path="/" element={page} />);
const opened = (goal: string, n: number, open = true) => {
  const event: Event = { kind: "route", goals: [goal], open };
  return entryOf(goal, event, new Date(n * 1000));
};
const held = async (...entries: ReturnType<typeof opened>[]) =>
  (await learnerStore()).add(entries.map((entry) => ({ ...entry, owner: null, sent: false })));
const where = () => screen.findByTestId("where");
const START = "What do you want to learn?";

const API = {
  "GET /api/me": SIGNED_OUT,
  "GET /api/routes?goal=salmon": { body: { ...SALMON, total: 17 } },
  "GET /api/routes?goal=gone": { status: 404, body: { detail: "gone", code: "CA0002" } },
};

beforeEach(() => window.localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

describe("/", () => {
  it("is Start for someone new", async () => {
    answering(API);
    at("/");
    expect(await screen.findByRole("heading", { name: START })).toBeInTheDocument();
  });

  it("is the route last opened for someone who has one", async () => {
    await held(opened("tpm", 1), opened("salmon", 2));
    answering(API);
    at("/");
    expect((await where()).textContent).toBe("/route?goal=salmon");
  });

  it("is Start once every route is removed", async () => {
    await held(opened("salmon", 1), opened("salmon", 2, false));
    answering(API);
    at("/");
    expect(await screen.findByRole("heading", { name: START })).toBeInTheDocument();
  });

  it("leads a search to Start, whatever routes there are", async () => {
    await held(opened("salmon", 1));
    answering(API);
    at("/?q=tpm");
    expect((await where()).textContent).toBe("/start?q=tpm");
  });

  it("passes over a route whose goal is gone", async () => {
    await held(opened("salmon", 1), opened("gone", 2));
    answering(API);
    at("/");
    expect((await where()).textContent).toBe("/route?goal=salmon");
  });

  it("waits for the account's log on a new browser, and never flashes Start", async () => {
    let send: (body: unknown) => void = () => {};
    const log = new Promise((resolve) => {
      send = resolve;
    });
    const fake = answering({
      ...API,
      "GET /api/me": { body: { ...(signedInAs("").body as object), evidence: null } },
    });
    const through = fake.getMockImplementation();
    fake.mockImplementation(async (url, init) => {
      if (!String(url).startsWith("/api/account/evidence")) return through?.(url, init) as never;
      return new Response(JSON.stringify(await log));
    });
    at("/");
    await waitFor(() =>
      expect(fake.mock.calls.some(([url]) => String(url).includes("evidence"))).toBe(true),
    );
    expect(screen.queryByRole("heading", { name: START })).toBeNull();
    send({ entries: [opened("salmon", 1)], next: null });
    expect((await where()).textContent).toBe("/route?goal=salmon");
  });

  it("settles when /api/me fails, asking no more than it must (review)", async () => {
    await held(opened("salmon", 1));
    const fake = answering({ ...API, "GET /api/me": { status: 503, body: {} } });
    at("/");
    expect((await where()).textContent).toBe("/route?goal=salmon");
    expect(fake.mock.calls.length).toBeLessThan(10);
  });

  it("is Start for someone new when /api/me fails", async () => {
    const fake = answering({ ...API, "GET /api/me": { status: 503, body: {} } });
    at("/");
    expect(await screen.findByRole("heading", { name: START })).toBeInTheDocument();
    await new Promise((settle) => setTimeout(settle, 200));
    expect(screen.getByRole("heading", { name: START })).toBeInTheDocument();
    expect(fake.mock.calls.length).toBeLessThan(10);
  });

  it("goes on with this browser's log when the sync throws", async () => {
    const store = await learnerStore();
    await store.add([{ ...opened("salmon", 1), owner: "u-1", sent: false }]);
    const broken = vi.spyOn(store, "adopt").mockRejectedValue(new Error("disk full"));
    answering({ ...API, "GET /api/me": signedInAs("learner") });
    at("/");
    expect((await where()).textContent).toBe("/route?goal=salmon");
    broken.mockRestore();
  });

  it("does not wait for ever on an account that never answers", async () => {
    await held(opened("salmon", 1));
    const { "GET /api/me": _, ...rest } = API;
    answering(rest);
    at("/");
    expect(
      await screen.findByRole("heading", { name: START }, { timeout: 4500 }),
    ).toBeInTheDocument();
  });
});
