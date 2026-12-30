import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { QUERIES } from "../api/queries";
import { answering, NO_ANSWERS, SIGNED_OUT, signedInAs } from "../test-kit.fixture";
import { fingerprint } from "./fingerprint";
import { entryOf } from "./log";
import { learnerStore } from "./shared";
import { keepSitting, readSitting, type Sitting } from "./sitting";
import { EvidenceSync, signOutAfterSending, useEvidence } from "./useEvidence";

const NONE = fingerprint([]);

function Known() {
  const { known, append, ready } = useEvidence();
  return (
    <div>
      <span data-testid="known">{[...known].sort().join(",")}</span>
      <span data-testid="ready">{String(ready)}</span>
      <button type="button" onClick={() => append("tpm", { kind: "known", source: "own-word" })}>
        mark
      </button>
    </div>
  );
}

function mounted(client = new QueryClient({ defaultOptions: { queries: { ...QUERIES } } })) {
  render(
    <QueryClientProvider client={client}>
      <EvidenceSync />
      <Known />
    </QueryClientProvider>,
  );
  return client;
}

const known = () => screen.getByTestId("known").textContent;

describe("useEvidence", () => {
  it("shows an appended entry at once, without asking again", async () => {
    answering({ "GET /api/me": SIGNED_OUT });
    mounted();
    await userEvent.click(await screen.findByRole("button", { name: "mark" }));
    expect(known()).toBe("tpm");
    expect(await (await learnerStore()).owned(null)).toHaveLength(1);
  });

  it("puts what was done last at the end, whatever the clock says (#619)", async () => {
    const before = entryOf("tpm", { kind: "forgotten" }, new Date("2031-01-01T00:00:00Z"));
    await (await learnerStore()).add([{ ...before, owner: null, sent: false }]);
    answering({ "GET /api/me": SIGNED_OUT });
    mounted();
    await waitFor(() => expect(screen.getByTestId("ready").textContent).toBe("true"));
    await userEvent.click(await screen.findByRole("button", { name: "mark" }));
    expect(known()).toBe("tpm");
  });

  it("says when the log has been read, and not before", async () => {
    answering({}); // /api/me never answers
    const client = mounted();
    expect(screen.getByTestId("ready").textContent).toBe("false");
    answering({ "GET /api/me": SIGNED_OUT });
    await client.resetQueries();
    await waitFor(() => expect(screen.getByTestId("ready").textContent).toBe("true"));
  });

  it("tells another tab, which then shows it too", async () => {
    answering({ "GET /api/me": SIGNED_OUT });
    const other = new QueryClient({ defaultOptions: { queries: { ...QUERIES } } });
    render(
      <QueryClientProvider client={other}>
        <EvidenceSync />
        <span data-testid="other">
          <OtherKnown />
        </span>
      </QueryClientProvider>,
    );
    mounted();
    await userEvent.click(await screen.findByRole("button", { name: "mark" }));
    await waitFor(() => expect(screen.getByTestId("other").textContent).toBe("tpm"));
  });

  it("sends a signed-in learner's answers about two seconds after the last", async () => {
    const fake = answering({
      "GET /api/me": { body: { ...(signedInAs("").body as object), evidence: NONE } },
      "POST /api/account/evidence": { body: { evidence: NONE } },
    });
    mounted();
    await userEvent.click(await screen.findByRole("button", { name: "mark" }));
    await waitFor(
      () => expect(fake.mock.calls.some(([url]) => url === "/api/account/evidence")).toBe(true),
      { timeout: 3500 },
    );
    expect((await (await learnerStore()).owned("u-1"))[0]?.sent).toBe(true);
  });

  it("fetches the account's log when the server is ahead, and shows it", async () => {
    const elsewhere = entryOf("k-mers", { kind: "known", source: "checks" });
    answering({
      "GET /api/me": {
        body: { ...(signedInAs("").body as object), evidence: fingerprint([elsewhere.id]) },
      },
      "GET /api/account/evidence?account=u-1&after=0": {
        body: { entries: [elsewhere], seen: 7, more: false, evidence: fingerprint([elsewhere.id]) },
      },
    });
    mounted();
    await waitFor(() => expect(known()).toBe("k-mers"));
    expect(await (await learnerStore()).seen("u-1")).toBe(7);
  });
});

function OtherKnown() {
  return <>{[...useEvidence().known].join(",")}</>;
}

describe("when /api/me fails (final review)", () => {
  it("is not taken for signed out: the account's entries stay and nothing is adopted", async () => {
    const store = await learnerStore();
    const sent = {
      ...entryOf("k-mers", { kind: "known", source: "checks" }),
      owner: "u-1",
      sent: true,
    };
    await store.add([sent]);
    answering({ "GET /api/me": { status: 503, body: {} } });
    mounted();
    await new Promise((settle) => setTimeout(settle, 300));
    expect(await store.owned("u-1")).toHaveLength(1);
    expect(screen.queryByRole("button", { name: "mark" })).not.toBeNull();
  });
});

describe("signOutAfterSending", () => {
  const GONE = { "DELETE /_allauth/browser/v1/auth/session": { status: 401, body: {} } };
  const answered = (sent: boolean) => ({
    ...entryOf("tpm", { kind: "known", source: "checks" }),
    owner: "u-1",
    sent,
  });

  it("sends the unsent entries, sees them held, signs out, then lets them go", async () => {
    const store = await learnerStore();
    const entry = answered(false);
    await store.add([entry]);
    const fake = answering({
      ...NO_ANSWERS,
      "POST /api/account/evidence": { body: { evidence: fingerprint([entry.id]) } },
      ...GONE,
    });
    await signOutAfterSending("u-1");
    expect(fake.mock.calls.map(([url, init]) => `${init?.method ?? "GET"} ${url}`)).toEqual([
      "GET /api/account/evidence?account=u-1&after=0",
      "POST /api/account/evidence",
      "DELETE /_allauth/browser/v1/auth/session",
    ]);
    expect(await store.owned("u-1")).toEqual([]);
  });

  it.each([
    ["the send fails", { ...NO_ANSWERS, "POST /api/account/evidence": { status: 503, body: {} } }],
    [
      "the server does not hold them after it",
      { ...NO_ANSWERS, "POST /api/account/evidence": { body: { evidence: NONE } } },
    ],
  ])("signs out and keeps them, on no page, when %s", async (_name, answers) => {
    const store = await learnerStore();
    // One of them marked sent: before, that was enough to delete it.
    await store.add([answered(false), answered(true)]);
    const fake = answering({ ...answers, ...GONE });
    await signOutAfterSending("u-1");
    expect(fake.mock.calls.at(-1)?.[1]?.method).toBe("DELETE");
    expect(await store.owned("u-1")).toHaveLength(2);
    answering({ "GET /api/me": SIGNED_OUT });
    mounted();
    await waitFor(() => expect(screen.getByTestId("ready").textContent).toBe("true"));
    expect(known()).toBe("");
  });

  it("in a tab still showing an account that left, takes nobody's signed-out answers", async () => {
    const store = await learnerStore();
    await store.add([{ ...answered(false), owner: null }]);
    answering({
      "GET /api/account/evidence?account=u-1&after=0": { status: 401, body: {} },
      ...GONE,
    });
    await signOutAfterSending("u-1");
    expect(await store.owned(null)).toHaveLength(1);
    expect(await store.owned("u-1")).toEqual([]);
  });

  it("does not wait for ever on a server that never answers", async () => {
    const store = await learnerStore();
    await store.add([answered(true)]);
    answering(GONE);
    vi.useFakeTimers({ toFake: ["setTimeout"] });
    const leaving = signOutAfterSending("u-1");
    await vi.waitFor(() => expect(vi.getTimerCount()).toBeGreaterThan(0));
    await vi.advanceTimersByTimeAsync(5000);
    vi.useRealTimers();
    await leaving;
    expect(await store.owned("u-1")).toHaveLength(1);
  });

  it("keeps an answer given while it was leaving", async () => {
    const store = await learnerStore();
    const [held, late] = [answered(true), answered(false)];
    await store.add([held]);
    answering({
      "GET /api/account/evidence?account=u-1&after=0": {
        body: { entries: [held], seen: 1, more: false, evidence: fingerprint([held.id]) },
      },
      "DELETE /_allauth/browser/v1/auth/session": () => {
        void store.add([late]);
        return { status: 401, body: {} };
      },
    });
    await signOutAfterSending("u-1");
    expect((await store.owned("u-1")).map((entry) => entry.id)).toEqual([late.id]);
  });
});

describe("signing in", () => {
  it("adopts what was answered signed out", async () => {
    const store = await learnerStore();
    const entry = entryOf("tpm", { kind: "known", source: "checks" });
    await store.add([{ ...entry, owner: null, sent: false }]);
    const fake = answering({
      "GET /api/me": { body: { ...(signedInAs("").body as object), evidence: NONE } },
      ...NO_ANSWERS,
      "POST /api/account/evidence": { body: { evidence: fingerprint([entry.id]) } },
    });
    mounted();
    await waitFor(async () => expect((await store.owned("u-1"))[0]?.sent).toBe(true));
    expect(await store.owned(null)).toEqual([]);
    expect(fake.mock.calls.some(([, init]) => init?.method === "POST")).toBe(true);
  });
});

describe("a session that merely ended (self-hosting part 2, A3)", () => {
  it("hides the account's entries, sent or not, and deletes none", async () => {
    const store = await learnerStore();
    await store.add([
      { ...entryOf("tpm", { kind: "known", source: "checks" }), owner: "u-1", sent: true },
    ]);
    answering({ "GET /api/me": SIGNED_OUT });
    mounted();
    await waitFor(() => expect(screen.getByTestId("ready").textContent).toBe("true"));
    expect(known()).toBe("");
    expect(await store.owned("u-1")).toHaveLength(1);
  });
});

describe("an entry of a kind this app does not know (A5)", () => {
  it("is on no page, and stays in the store", async () => {
    const store = await learnerStore();
    const strange = { ...entryOf("tpm", { kind: "forgotten" }), kind: "dreamt", v: 9 } as never;
    const mine = entryOf("k-mers", { kind: "known", source: "checks" });
    await store.add([
      { ...(strange as object), owner: null, sent: false } as never,
      { ...mine, owner: null, sent: false },
    ]);
    answering({ "GET /api/me": SIGNED_OUT });
    mounted();
    await waitFor(() => expect(known()).toBe("k-mers"));
    expect(await store.owned(null)).toHaveLength(2);
  });
});

describe("a self-test's place (M8.7 S3)", () => {
  const begun = {
    v: 1,
    at: "2026-12-19T10:00:00.000Z",
    seed: "1",
    length: 10,
    topics: [],
    picks: [],
    answers: [],
    done: false,
  };

  it("goes with whoever signs in, and leaves when they sign out", async () => {
    keepSitting(null, ["salmon"], begun as Sitting);
    answering({
      "GET /api/me": { body: { ...(signedInAs("").body as object), evidence: NONE } },
      ...NO_ANSWERS,
      "DELETE /_allauth/browser/v1/auth/session": { status: 401, body: {} },
    });
    mounted();
    await waitFor(() => expect(readSitting("u-1", ["salmon"])?.seed).toBe("1"));
    expect(readSitting(null, ["salmon"])).toBeNull();
    await signOutAfterSending("u-1");
    expect(readSitting("u-1", ["salmon"])).toBeNull();
  });
});

describe("when a later /api/me fails", () => {
  it("stays whoever was signed in: one failed refresh signs nobody out", async () => {
    let broken = false;
    answering({
      "GET /api/me": () =>
        broken
          ? { status: 500, body: {} }
          : { body: { ...(signedInAs("").body as object), evidence: NONE } },
    });
    const store = await learnerStore();
    await store.add([
      { ...entryOf("k-mers", { kind: "known", source: "checks" }), owner: "u-1", sent: true },
    ]);
    const client = mounted();
    await waitFor(() => expect(known()).toBe("k-mers"));
    broken = true;
    await client.refetchQueries({ queryKey: ["me"] });
    expect(client.getQueryState(["me"])?.status).toBe("error");
    await new Promise((settle) => setTimeout(settle, 100));
    expect(known()).toBe("k-mers");
  });
});
