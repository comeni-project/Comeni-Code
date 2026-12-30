import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { NodeOut } from "../api/schema";
import { learnerStore } from "../learner/shared";
import { RoutePage } from "../route/RoutePage";
import { SALMON } from "../route/salmon.fixture";
import { DE_BRUIJN } from "./debruijn.fixture";
import { NodePage } from "./NodePage";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

/** Read mapping as the page would get it: a node that is on the Salmon route. */
const READ_MAPPING: NodeOut = {
  ...DE_BRUIJN,
  id: "read-mapping",
  title: "Mapping reads to a reference",
  region: { id: "sequence-analysis", name: "Sequence analysis" },
  level: "introductory",
  resources: [],
  questions: [],
  blocks: [{ kind: "text", markdown: "Reads are placed on a reference.\n" }],
};

/** One stub for both endpoints; a node the map doesn't hold is the API's 404. */
function answering(nodes: NodeOut[] = [DE_BRUIJN, READ_MAPPING]) {
  const stub = vi.fn(async (url: string) => {
    // The route, not its connecting text (/api/routes/text), which this stub never answers.
    if (url.startsWith("/api/routes?")) return json(SALMON);
    if (url.startsWith("/api/routes/text")) return new Promise<Response>(() => {});
    const node = nodes.find((one) => url === `/api/nodes/${one.id}`);
    return node ? json(node) : json({ detail: "No topic with id 'nope'." }, 404);
  });
  vi.stubGlobal("fetch", stub);
  return stub;
}

/** Where the page is now, said on it. */
function Address() {
  const { pathname, search } = useLocation();
  return <output>{pathname + search}</output>;
}

function open(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/node/:id" element={<NodePage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.localStorage.clear();
});

describe("the Node page", () => {
  it("puts the node's id in the address when it was opened by another of its names", async () => {
    const stub = vi.fn(async (url: string) => {
      if (url === "/api/nodes/dbg" || url === "/api/nodes/de-bruijn-graphs") return json(DE_BRUIJN);
      if (url.startsWith("/api/routes?")) return json(SALMON);
      return new Promise<Response>(() => {});
    });
    vi.stubGlobal("fetch", stub);
    render(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter initialEntries={["/node/dbg?goal=salmon"]}>
          <Address />
          <Routes>
            <Route path="/node/:id" element={<NodePage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await screen.findByRole("heading", { level: 1, name: "de Bruijn graphs" });
    expect(screen.getByText("/node/de-bruijn-graphs?goal=salmon")).toBeInTheDocument();
  });

  it("names the node, its region, its level and its time", async () => {
    answering();
    open("/node/de-bruijn-graphs");
    expect(
      await screen.findByRole("heading", { level: 1, name: "de Bruijn graphs" }),
    ).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Breadcrumb" })).toHaveTextContent(
      "Algorithms › de Bruijn graphs",
    );
    expect(screen.getAllByText("Intermediate")[0]).toBeInTheDocument();
    // 15 minutes of reading and one for each of the two questions.
    expect(screen.getByText("About 17 min with the questions")).toBeInTheDocument();
  });

  it("puts the claim in the board's box", async () => {
    answering();
    open("/node/de-bruijn-graphs");
    const box = await screen.findByRole("region", { name: "What you’ll be able to do" });
    expect(box).toHaveTextContent(DE_BRUIJN.claim);
  });

  it("links each need, keeping the route, and ticks only what is known", async () => {
    answering();
    open("/node/de-bruijn-graphs?goal=salmon&known=k-mers");
    const needs = await screen.findByRole("list", { name: "Before this, all of:" });
    const kmers = within(needs).getByRole("link", { name: /k-mers/ });
    expect(kmers).toHaveAttribute("href", "/node/k-mers?goal=salmon&known=k-mers");
    expect(within(kmers).getByLabelText("known")).toBeInTheDocument();
    const others = within(needs)
      .getAllByRole("link")
      .filter((link) => link !== kmers);
    for (const link of others) expect(within(link).queryByLabelText("known")).toBeNull();
  });

  it("draws the body's headings, and none of its HTML", async () => {
    answering([
      {
        ...DE_BRUIJN,
        blocks: [...DE_BRUIJN.blocks, { kind: "text", markdown: "<script>alert(1)</script>\n" }],
      },
    ]);
    const { container } = open("/node/de-bruijn-graphs");
    expect(
      await screen.findByRole("heading", { level: 2, name: "Further reading" }),
    ).toHaveAttribute("id", "further-reading");
    expect(container.querySelector("script")).toBeNull();
  });

  it("asks each question where its marker is", async () => {
    answering();
    open("/node/de-bruijn-graphs");
    const first = await screen.findByText(DE_BRUIJN.questions[0]?.ask ?? "");
    const second = screen.getByText(DE_BRUIJN.questions[1]?.ask ?? "");
    const code = screen.getByText(/ACGTTGCA/, { selector: "code" });
    const reading = screen.getByRole("heading", { name: "Further reading" });
    const follows = (a: Node, b: Node) =>
      Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    expect(follows(code, first)).toBe(true);
    expect(follows(first, second)).toBe(true);
    expect(follows(second, reading)).toBe(true);
    expect(screen.queryByText(/:::\{try\}/)).toBeNull();
  });

  it("draws a callout where the author put it", async () => {
    answering([
      {
        ...READ_MAPPING,
        blocks: [
          { kind: "text", markdown: "Before.\n\n" },
          { kind: "callout", callout: "caveat", title: "Mind the strand", markdown: "Inside.\n" },
          { kind: "text", markdown: "\nAfter.\n" },
        ],
      },
    ]);
    open("/node/read-mapping");
    const box = await screen.findByRole("note", { name: "Caveat: Mind the strand" });
    const follows = (a: Node, b: Node) =>
      Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    expect(follows(screen.getByText("Before."), box)).toBe(true);
    expect(follows(box, screen.getByText("After."))).toBe(true);
  });

  it("lists Learn it and the body's sections on this page", async () => {
    answering();
    open("/node/de-bruijn-graphs");
    const contents = await screen.findByRole("navigation", { name: "On this page" });
    expect(within(contents).getByRole("link", { name: "Learn it" })).toHaveAttribute(
      "href",
      "#learn-it",
    );
    expect(within(contents).getByRole("link", { name: "Further reading" })).toHaveAttribute(
      "href",
      "#further-reading",
    );
  });

  it("shows the neighbours with each one's level and time, in a rail around the node", async () => {
    const deeperCard = {
      id: "pufferfish-index",
      title: "The pufferfish index",
      level: "advanced" as const,
      minutes: 14,
      reason: "The index Salmon builds is a compacted de Bruijn graph.",
    };
    answering([{ ...DE_BRUIJN, goes_deeper: [deeperCard] }]);
    open("/node/de-bruijn-graphs?goal=salmon");
    await screen.findByRole("heading", { level: 1 });
    const deeper = screen.getByRole("list", { name: "Goes deeper" });
    const row = within(deeper).getByRole("link", { name: /The pufferfish index/ });
    expect(row).toHaveAttribute("href", "/node/pufferfish-index?goal=salmon");
    expect(row).toHaveTextContent("Advanced · 14 min");
    expect(screen.getByRole("list", { name: "Needed by" })).toBeInTheDocument();
  });

  it("folds the rail away to give the body its width, and brings it back", async () => {
    answering();
    const { container } = open("/node/de-bruijn-graphs");
    await screen.findByRole("heading", { level: 1 });
    const total = DE_BRUIJN.needed_by.length;
    // Narrower than a wide screen, the rail starts folded.
    const show = screen.getByRole("button", { name: `Around this node · ${total}` });
    expect(show).toHaveAttribute("aria-expanded", "false");
    expect(container.querySelector("main")).toHaveAttribute("data-rail", "folded");
    await userEvent.click(show);
    expect(container.querySelector("main")).toHaveAttribute("data-rail", "open");
    await userEvent.click(screen.getByRole("button", { name: "Fold the rail" }));
    expect(container.querySelector("main")).toHaveAttribute("data-rail", "folded");
  });

  it("leaves out a group with nothing in it", async () => {
    answering([{ ...DE_BRUIJN, related: [] }]);
    open("/node/de-bruijn-graphs");
    await screen.findByRole("heading", { level: 1 });
    expect(screen.queryByRole("list", { name: "Related" })).toBeNull();
  });

  it("marks the goal in Needed by", async () => {
    answering([
      {
        ...READ_MAPPING,
        needed_by: [
          { id: "salmon", title: "Salmon", level: "intermediate", minutes: 15, reason: "x" },
        ],
      },
    ]);
    open("/node/read-mapping?goal=salmon");
    const needed = await screen.findByRole("list", { name: "Needed by" });
    expect(within(needed).getByRole("link", { name: /Salmon/ })).toHaveTextContent("your goal");
  });
});

describe("the route strip", () => {
  it("says where the node sits on the route it was opened from", async () => {
    answering();
    open("/node/read-mapping?goal=salmon");
    const strip = await screen.findByRole("region", { name: "Your route" });
    expect(await within(strip).findByText(/On your route to/)).toHaveTextContent(
      "On your route to Salmon",
    );
    expect(strip).toHaveTextContent("Sequence analysis line");
    expect(strip).toHaveTextContent("stop 10 of 17");
    expect(strip).toHaveTextContent("unlocks Reads that map to several places, Salmon");
    expect(within(strip).getByRole("link", { name: "Back to the route" })).toHaveAttribute(
      "href",
      "/route?goal=salmon&stop=read-mapping",
    );
  });

  it("says so when the node is not on that route", async () => {
    answering();
    open("/node/de-bruijn-graphs?goal=salmon");
    const strip = await screen.findByRole("region", { name: "Your route" });
    await within(strip).findByText(/Not on your route to/);
    expect(strip).toHaveTextContent("Not on your route to Salmon");
    expect(within(strip).getByRole("link", { name: "Back to the route" })).toHaveAttribute(
      "href",
      "/route?goal=salmon",
    );
  });

  it("is not there when the page was opened on its own", async () => {
    const stub = answering();
    open("/node/de-bruijn-graphs");
    await screen.findByRole("heading", { level: 1 });
    expect(screen.queryByRole("region", { name: "Your route" })).toBeNull();
    expect(stub.mock.calls.some(([url]) => String(url).startsWith("/api/routes"))).toBe(false);
  });
});

describe("the Node page's states", () => {
  it("prints the API's sentence for a node that does not exist", async () => {
    answering();
    open("/node/nope");
    expect(await screen.findByText(/No topic with id 'nope'/)).toBeInTheDocument();
    expect(screen.getByRole("main")).toHaveTextContent("No topic with id 'nope'");
    expect(screen.getByRole("link", { name: /Start/ })).toHaveAttribute("href", "/start");
  });

  it("has no Learn it without resources, and none in its contents", async () => {
    answering();
    open("/node/read-mapping");
    await screen.findByRole("heading", { level: 1 });
    expect(screen.queryByRole("heading", { name: "Learn it" })).toBeNull();
    expect(screen.queryByRole("navigation", { name: "On this page" })).toBeNull();
    expect(screen.getByText("About 15 min")).toBeInTheDocument();
  });

  it("says it is loading while it waits", () => {
    vi.stubGlobal("fetch", () => new Promise(() => {}));
    open("/node/de-bruijn-graphs");
    expect(screen.getByText("Loading the page…")).toBeInTheDocument();
  });
});

describe("the problem", () => {
  it("is drawn at its block with a dataset of this browser's own", async () => {
    const withProblem: NodeOut = {
      ...DE_BRUIJN,
      blocks: [...DE_BRUIJN.blocks, { kind: "problem" }],
      problem: {
        title: "Construct a de Bruijn graph",
        rung: 3,
        statement: "Return the edges.",
        given: "k, then reads",
        returns: "edges",
        sample_dataset: "3\nACGTT\n",
        sample_output: "ACG -> CGT\n",
        hints: [],
        callouts: [],
        kit: "de-bruijn-edges",
        size: 2482,
        version: "0123456789ab",
      },
    };
    answering([withProblem]);
    open("/node/de-bruijn-graphs");
    const region = await screen.findByRole("region", { name: "Construct a de Bruijn graph" });
    expect(within(region).getByRole("button", { name: "Download" })).toBeInTheDocument();
    expect(within(region).getByRole("textbox", { name: "Your answer" })).toBeInTheDocument();
  });
});

describe("the Node page and evidence (M8.2 D7)", () => {
  const ONE_TRY: NodeOut = {
    ...READ_MAPPING,
    questions: [
      {
        id: "where",
        ask: "Where does a read go?",
        answer: {
          kind: "choice",
          options: [
            { text: "On the reference", right: true },
            { text: "Nowhere", right: false },
          ],
        },
        hints: [],
        rationale: "It is placed where it matches.",
      },
    ],
    blocks: [
      { kind: "text", markdown: "Reads are placed on a reference.\n" },
      { kind: "try", question: "where" },
    ],
  };

  it("offers I've got this at the end of a node with no checks", async () => {
    answering();
    open("/node/read-mapping?goal=salmon");
    expect(await screen.findByRole("button", { name: "I've got this" })).toBeInTheDocument();
  });

  it("shows nothing at the end until a node's checks are passed", async () => {
    answering();
    open("/node/de-bruijn-graphs?goal=salmon");
    await screen.findByRole("heading", { level: 1 });
    expect(screen.queryByRole("button", { name: "I've got this" })).toBeNull();
    expect(screen.queryByText("Known")).toBeNull();
  });

  it("done when: answering a node's checks drops it from its route, across a reload", async () => {
    const stub = answering([DE_BRUIJN, ONE_TRY]);
    const page = open("/node/read-mapping?goal=salmon");
    await userEvent.click(await screen.findByRole("button", { name: /Try it/ }));
    await userEvent.click(screen.getByRole("button", { name: "On the reference" }));
    expect(await screen.findByText("Known")).toBeInTheDocument();
    page.unmount();

    // A reload: a fresh query client, the same browser store.
    expect(await (await learnerStore()).owned(null)).not.toHaveLength(0);
    stub.mockClear();
    render(
      <QueryClientProvider
        client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
      >
        <MemoryRouter initialEntries={["/route?goal=salmon"]}>
          <RoutePage />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await vi.waitFor(() =>
      expect(stub).toHaveBeenCalledWith(
        "/api/routes?goal=salmon&known=read-mapping",
        expect.anything(),
      ),
    );
  });
});
