import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { RouteOut } from "../api/schema";
import { type Event, entryOf } from "../learner/log";
import { routesOf } from "../learner/routes";
import { learnerStore } from "../learner/shared";
import { keepSitting } from "../learner/sitting";
import { EvidenceSync } from "../learner/useEvidence";
import { Where } from "../test-kit.fixture";
import { RoutePage } from "./RoutePage";
import { SALMON } from "./salmon.fixture";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const WHOLE: RouteOut = {
  ...SALMON,
  total: 17,
  stops: SALMON.stops.map((stop) => ({ ...stop, exam: 4 })),
};
/** The route without these, as the weaver leaves it. */
const without = (...gone: string[]): RouteOut => {
  const stops = WHOLE.stops
    .filter((stop) => !gone.includes(stop.id))
    .map((stop) => ({ ...stop, needed_by: stop.needed_by.filter((by) => !gone.includes(by.id)) }));
  return { ...WHOLE, stops, minutes: stops.reduce((sum, stop) => sum + stop.minutes, 0) };
};

/** Every question answered with the whole route, and one that names what is known with `left`. */
const answering = (
  left: unknown = WHOLE,
  whole: unknown = WHOLE,
  status = 200,
  authoring = true,
) => {
  const stub = vi.fn(async (url: string) =>
    url.startsWith("/api/routes?")
      ? json(/[?&](known|forgotten)=/.test(url) ? left : whole, status)
      : json({ user: null, site: { authoring, sign_up: true, mail: true } }),
  );
  vi.stubGlobal("fetch", stub);
  return stub;
};

const told = async (...events: [string, Event][]) =>
  (await learnerStore()).add(
    events.map(([node, event], n) => ({
      ...entryOf(node, event, new Date(Date.UTC(2026, 0, 1, 0, 0, n))),
      owner: null,
      sent: false,
    })),
  );
const KNOWN: Event = { kind: "known", source: "checks" };
const routes = async () =>
  (await (await learnerStore()).owned(null)).filter((entry) => entry.kind === "route");

function open(path = "/route?goal=salmon") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <EvidenceSync />
        <Routes>
          <Route path="/route" element={<RoutePage />} />
          <Route path="*" element={<Where />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.localStorage.clear();
});

const FIRST = ["dna-and-genes", "gene-expression", "k-mers"];

describe("the route", () => {
  it("names the goal, says what it is, and how long is left", async () => {
    answering();
    open();
    expect(
      await screen.findByRole("heading", { level: 1, name: "Your route to Salmon" }),
    ).toBeVisible();
    const salmon = SALMON.stops.find((stop) => stop.id === "salmon");
    expect(screen.getByText(salmon?.claim ?? "")).toBeInTheDocument();
    expect(screen.getByText("about 3 h 4 min left")).toBeInTheDocument();
  });

  it("draws the whole route, with what is done filled in and what is next ringed", async () => {
    await told(...FIRST.map((id): [string, Event] => [id, KNOWN]));
    answering(without(...FIRST));
    open();
    expect(await screen.findByRole("button", { name: /^DNA and genes.*known$/ })).toBeVisible();
    expect(screen.getByRole("button", { name: /^Splicing.*up next$/ })).toBeVisible();
    expect(screen.getByRole("button", { name: /^Probability.*ready$/ })).toBeVisible();
    expect(screen.getByRole("button", { name: /^Likelihood/ })).not.toHaveAccessibleName(/ready/);
  });

  it("says there is no goal yet, with a way to Start", async () => {
    answering();
    open("/route");
    expect(await screen.findByText("No goal yet")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Start/ })).toHaveAttribute("href", "/start");
  });

  it("asks the API for the goal and the known set in the url", async () => {
    const stub = answering();
    open("/route?goal=salmon&known=read-mapping");
    await screen.findByRole("heading", { level: 1 });
    expect(stub).toHaveBeenCalledWith(
      "/api/routes?goal=salmon&known=read-mapping",
      expect.anything(),
    );
  });

  it("prints the API's own sentence when a goal is gone", async () => {
    const gone = { detail: "No topic with id 'zzz'." };
    answering(gone, gone, 404);
    open("/route?goal=zzz");
    expect(await screen.findByText(/No topic with id 'zzz'/)).toBeInTheDocument();
  });

  it("says when it cannot reach the API", async () => {
    vi.stubGlobal("fetch", async () => {
      throw new TypeError("no network");
    });
    open();
    expect(await screen.findByText(/Can't reach the API · network error/)).toBeInTheDocument();
  });
});

describe("up next", () => {
  const card = () => screen.findByRole("region", { name: "Up next" });

  it("is one topic with its claim, its minutes, what it unlocks, and one way on", async () => {
    await told(...FIRST.map((id): [string, Event] => [id, KNOWN]));
    answering(without(...FIRST));
    open();
    await waitFor(async () => expect(await card()).toHaveTextContent("Splicing"));
    const next = await card();
    expect(next).toHaveTextContent("10 min");
    expect(next).toHaveTextContent("unlocks Transcripts and isoforms");
    expect(within(next).getByRole("link", { name: "Continue" })).toHaveAttribute(
      "href",
      "/node/splicing?goal=salmon",
    );
  });

  it("is where the learner last was", async () => {
    await told(["probability", { kind: "answer", check: "q", right: false, hints: 0 }]);
    answering();
    open();
    await waitFor(async () => expect(await card()).toHaveTextContent("Probability"));
  });

  it("says so when the route is done", async () => {
    const all = WHOLE.stops.map((stop) => stop.id);
    await told(...all.map((id): [string, Event] => [id, KNOWN]));
    answering(without(...all.filter((id) => id !== "salmon")));
    open();
    expect(await screen.findByText("Route finished")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Continue" })).toBeNull();
    expect(screen.getByRole("link", { name: /Salmon.*17\/17/ })).toBeInTheDocument();
  });
});

describe("beside the route", () => {
  it("offers what else can start, each on its own page", async () => {
    answering();
    open();
    const ready = await screen.findByRole("list", { name: "Also ready" });
    expect(within(ready).getByRole("link", { name: /Probability/ })).toHaveAttribute(
      "href",
      "/node/probability?goal=salmon",
    );
    expect(ready).not.toHaveTextContent("DNA and genes"); // that is up next
  });

  it("says what is known by subject", async () => {
    await told(...FIRST.map((id): [string, Event] => [id, KNOWN]));
    answering(without(...FIRST));
    open();
    const subjects = await screen.findByRole("list", { name: "What you know" });
    await waitFor(() => expect(subjects).toHaveTextContent("Molecular biology2/4"));
    expect(subjects).toHaveTextContent("Statistics0/4");
    expect(screen.getByRole("link", { name: "All 3 topics" })).toHaveAttribute(
      "href",
      "/knowledge",
    );
  });

  it("explains the stop picked on the map", async () => {
    answering();
    open();
    await userEvent.click(await screen.findByRole("button", { name: /^k-mers/ }));
    const panel = screen.getByRole("complementary", { name: "k-mers" });
    expect(panel).toHaveTextContent("Why it's on this route");
    expect(panel).toHaveTextContent("Mapping reads to a reference needs it");
    expect(within(panel).getByRole("link", { name: "Open page" })).toHaveAttribute(
      "href",
      "/node/k-mers?goal=salmon",
    );
  });
});

describe("the list", () => {
  it("has every topic by subject, with its state, each leading to its page", async () => {
    await told(...FIRST.map((id): [string, Event] => [id, KNOWN]));
    answering(without(...FIRST));
    open("/route?goal=salmon&view=list");
    const biology = await screen.findByRole("region", { name: "Molecular biology" });
    await waitFor(() => expect(biology).toHaveTextContent("2/4"));
    const topic = (name: RegExp) => screen.getByRole("link", { name });
    expect(topic(/^DNA and genes, known/)).toHaveAttribute(
      "href",
      "/node/dna-and-genes?goal=salmon",
    );
    expect(topic(/^Splicing, up next/)).toBeInTheDocument();
    expect(topic(/^Probability, ready/)).toBeInTheDocument();
    expect(topic(/^Likelihood 10 min/)).toBeInTheDocument();
  });

  it("is what a phone opens on, until the map is chosen", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({
      matches: query.includes("max-width"),
      addEventListener: () => {},
      removeEventListener: () => {},
    }));
    answering();
    open();
    expect(await screen.findByRole("region", { name: "Molecular biology" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("radio", { name: "Map" }));
    expect(screen.queryByRole("region", { name: "Molecular biology" })).toBeNull();
  });

  it("never calls known a stop that only left with another", async () => {
    await told(["transcripts-and-isoforms", KNOWN]);
    answering(without("transcripts-and-isoforms", "splicing", "gene-expression"));
    open("/route?goal=salmon&view=list");
    expect(await screen.findByRole("link", { name: /^Transcripts.*known/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /^Splicing/ })).toHaveAccessibleName(
      /^Splicing, not needed now/,
    );
  });
});

describe("a learner's routes", () => {
  const opened = (...goals: string[]): [string, Event] => [
    goals[0] ?? "",
    { kind: "route", goals, open: true },
  ];

  it("remembers a route as it is opened, once", async () => {
    answering();
    const { unmount } = open();
    await waitFor(async () => expect(await routes()).toHaveLength(1));
    unmount();
    open();
    await screen.findByRole("heading", { level: 1 });
    await new Promise((settle) => setTimeout(settle, 50));
    expect(await routes()).toMatchObject([{ node: "salmon", goals: ["salmon"], open: true }]);
  });

  it("is written once a visit, so two tabs on two routes leave each other alone", async () => {
    answering();
    open();
    await waitFor(async () => expect(await routes()).toHaveLength(1));
    const later = entryOf("tpm", { kind: "route", goals: ["tpm"], open: true });
    await (await learnerStore()).add([{ ...later, owner: null, sent: false }]);
    const other = new BroadcastChannel("code-learner");
    other.postMessage("changed");
    await new Promise((settle) => setTimeout(settle, 80));
    other.close();
    expect(await routes()).toHaveLength(2);
  });

  it("are tabs with how far along each is, in the order they were begun", async () => {
    await told(opened("salmon"), opened("tpm"), ["k-mers", KNOWN]);
    answering(without("k-mers"));
    open();
    const tabs = await screen.findByRole("navigation", { name: "Your routes" });
    await waitFor(() => expect(within(tabs).getAllByRole("link")).toHaveLength(4));
    const [salmon, , add] = within(tabs).getAllByRole("link");
    await waitFor(() => expect(salmon).toHaveAccessibleName("Salmon 1/17"));
    expect(salmon).toHaveAttribute("aria-current", "page");
    expect(add).toHaveAccessibleName("New route");
    expect(add).toHaveAttribute("href", "/start");
  });

  it("work out a tab's progress here, from its whole route asked once (the second audit)", async () => {
    await told(opened("salmon"), opened("tpm"), ["k-mers", KNOWN]);
    const stub = answering(without("k-mers"));
    open();
    const tabs = await screen.findByRole("navigation", { name: "Your routes" });
    await waitFor(() => expect(within(tabs).getAllByRole("link")).toHaveLength(4));
    const asked = stub.mock.calls
      .map(([url]) => String(url))
      .filter((url) => url.includes("goal=tpm"));
    expect(asked).toEqual(["/api/routes?goal=tpm"]);
  });

  it("past four wait behind a menu, the open one never among them", async () => {
    const goals = ["a", "b", "c", "d", "e", "salmon"];
    await told(...goals.map((goal) => opened(goal)));
    answering();
    open();
    const tabs = await screen.findByRole("navigation", { name: "Your routes" });
    const menu = await within(tabs).findByRole("button", { name: "2 more" });
    expect(tabs.querySelector('[aria-current="page"]')).not.toBeNull();
    await userEvent.click(menu);
    expect(within(tabs).getAllByRole("link")).toHaveLength(4 + 2 + 2);
  });

  it("one whose goal is gone has no tab", async () => {
    await told(opened("gone"), opened("salmon"));
    const stub = answering();
    const real = stub.getMockImplementation();
    stub.mockImplementation(async (url: string) =>
      url.includes("goal=gone")
        ? json({ detail: "gone", code: "CA0002" }, 404)
        : (real?.(url) as never),
    );
    open();
    const tabs = await screen.findByRole("navigation", { name: "Your routes" });
    await waitFor(() => expect(within(tabs).getAllByRole("link")).toHaveLength(3));
  });

  it("removing one forgets the route and nothing learned", async () => {
    await told(["k-mers", KNOWN]);
    answering();
    open();
    await userEvent.click(await screen.findByRole("button", { name: "More" }));
    await userEvent.click(screen.getByRole("button", { name: "Remove this route" }));
    expect(screen.getByTestId("where").textContent).toBe("/");
    await waitFor(async () =>
      expect((await routes()).map((entry) => entry.kind === "route" && entry.open).sort()).toEqual([
        false,
        true,
      ]),
    );
    const log = await (await learnerStore()).owned(null);
    expect(log.some((entry) => entry.kind === "known")).toBe(true);
  });
});

describe("the route and the learner's evidence (M8.2 D2)", () => {
  it("asks for what is left with the URL's own known first, and what was forgotten", async () => {
    await told(["read-mapping", KNOWN], ["k-mers", KNOWN], ["k-mers", { kind: "forgotten" }]);
    const stub = answering();
    open("/route?goal=salmon&known=tpm");
    await waitFor(() =>
      expect(stub).toHaveBeenCalledWith(
        "/api/routes?goal=salmon&known=tpm&known=read-mapping&forgotten=k-mers",
        expect.anything(),
      ),
    );
  });

  it("links with the URL's known only, never what the evidence added", async () => {
    await told(["read-mapping", KNOWN]);
    answering(without("read-mapping", "tpm"));
    open("/route?goal=salmon&known=tpm");
    expect(await screen.findByRole("link", { name: "Continue" })).toHaveAttribute(
      "href",
      "/node/dna-and-genes?goal=salmon&known=tpm",
    );
  });
});

describe("testing and skipping", () => {
  const more = async () => userEvent.click(await screen.findByRole("button", { name: "More" }));
  const begun = (done: boolean) =>
    keepSitting(null, ["salmon"], {
      v: 1,
      at: "2026-12-19T10:00:00.000Z",
      seed: "1",
      length: 10,
      topics: ["tpm"],
      picks: [{ node: "tpm", check: "q" }],
      answers: [],
      done,
    });

  it("offers a self-test, and to skip what is known behind More", async () => {
    answering();
    open("/route?goal=salmon&known=tpm");
    expect(await screen.findByRole("link", { name: "Test yourself" })).toHaveAttribute(
      "href",
      "/test?goal=salmon&known=tpm&new=1",
    );
    await more();
    expect(screen.getByRole("link", { name: "Skip what I know" })).toHaveAttribute(
      "href",
      "/placement?goal=salmon&known=tpm",
    );
    expect(screen.queryByRole("link", { name: "Start a new test" })).toBeNull();
  });

  it("continues a test left unfinished, and can start another", async () => {
    begun(false);
    answering();
    open();
    expect(await screen.findByRole("link", { name: "Continue your test" })).toHaveAttribute(
      "href",
      "/test?goal=salmon",
    );
    await more();
    expect(screen.getByRole("link", { name: "Start a new test" })).toBeInTheDocument();
  });

  it("offers neither when no stop has the questions", async () => {
    const bare = { ...SALMON, total: 17 };
    answering(bare, bare);
    open();
    await more();
    expect(screen.queryByRole("link", { name: "Skip what I know" })).toBeNull();
    expect(screen.queryByRole("link", { name: /test/i })).toBeNull();
  });
});

describe("a route that is partly gone (review)", () => {
  const PARTLY: RouteOut = { ...WHOLE, goals: ["salmon"], missing_goals: ["gone"] };

  it("is one route with one tab, requests what is missing, and stays removed", async () => {
    await told(["gone", { kind: "route", goals: ["gone", "salmon"], open: true }]);
    answering(PARTLY, PARTLY);
    open("/route?goal=gone&goal=salmon");
    expect(await screen.findByRole("link", { name: "Request gone" })).toHaveAttribute(
      "href",
      "/request?goal=gone&node=gone&route_goal=gone&route_goal=salmon",
    );
    const tabs = screen.getByRole("navigation", { name: "Your routes" });
    expect(within(tabs).getAllByRole("link")).toHaveLength(3);
    expect(await routes()).toHaveLength(1);
    await userEvent.click(screen.getByRole("button", { name: "More" }));
    await userEvent.click(screen.getByRole("button", { name: "Remove this route" }));
    await waitFor(async () => expect(routesOf(await routes())).toEqual([]));
  });

  it("offers no request where lessons are not written", async () => {
    answering(PARTLY, PARTLY, 200, false);
    open("/route?goal=gone&goal=salmon");
    const missing = await screen.findByRole("region", { name: "Not written yet" });
    expect(missing).toHaveTextContent("gone");
    expect(missing).not.toHaveTextContent(/request/i);
    expect(screen.queryByRole("link", { name: /Request/ })).toBeNull();
  });

  it("offers none either when no goal is written", async () => {
    answering({ detail: "No.", code: "CA0301" }, { detail: "No.", code: "CA0301" }, 404, false);
    open("/route?goal=gone");
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /Request/ })).toBeNull();
  });

  it("can be removed once all of it is gone", async () => {
    await told(["gone", { kind: "route", goals: ["gone"], open: true }]);
    const gone = { detail: "No topic with id 'gone'." };
    answering(gone, gone, 404);
    open("/route?goal=gone");
    await screen.findByText(/No topic with id 'gone'/);
    await userEvent.click(await screen.findByRole("button", { name: "More" }));
    await userEvent.click(screen.getByRole("button", { name: "Remove this route" }));
    await waitFor(async () => expect(routesOf(await routes())).toEqual([]));
  });
});

describe("when the log cannot be read (review)", () => {
  it("draws the route with nothing known", async () => {
    const broken = vi.spyOn(await learnerStore(), "owned").mockRejectedValue(new Error("lost"));
    answering();
    open();
    expect(await screen.findByRole("heading", { level: 1 })).toBeInTheDocument();
    broken.mockRestore();
  });
});

describe("the tabs, between routes (review)", () => {
  it("keep the List as the view", async () => {
    await told(["tpm", { kind: "route", goals: ["tpm"], open: true }]);
    answering();
    open("/route?goal=salmon&view=list");
    const tabs = await screen.findByRole("navigation", { name: "Your routes" });
    await waitFor(() =>
      expect(within(tabs).getAllByRole("link")[0]).toHaveAttribute(
        "href",
        "/route?goal=tpm&view=list",
      ),
    );
  });
});
