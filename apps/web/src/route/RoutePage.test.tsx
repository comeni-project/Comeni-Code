import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { entryOf } from "../learner/log";
import { learnerStore } from "../learner/shared";
import { keepSitting } from "../selftest/sitting";
import { RoutePage } from "./RoutePage";
import { SALMON } from "./salmon.fixture";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const answering = (body: unknown, status = 200) => {
  const stub = vi.fn(async () => json(body, status));
  vi.stubGlobal("fetch", stub);
  return stub;
};

function open(path = "/route?goal=salmon") {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <RoutePage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.localStorage.clear();
});

describe("the Route page", () => {
  it("names the goal, says what it leads to, and shows the span", async () => {
    answering(SALMON);
    open();
    expect(await screen.findByRole("heading", { level: 1, name: "Learn Salmon" })).toBeVisible();
    const salmon = SALMON.stops.find((stop) => stop.id === "salmon");
    expect(screen.getByText(salmon?.claim ?? "")).toBeInTheDocument();
    expect(screen.getByText("First steps → Intermediate")).toBeInTheDocument();
  });

  it("counts the stops and the time", async () => {
    answering(SALMON);
    open();
    expect(await screen.findByText("17 stops")).toBeInTheDocument();
    expect(screen.getByText("about 3 h 4 min")).toBeInTheDocument();
  });

  it("names each line in the rail with how many stops it holds", async () => {
    answering(SALMON);
    const { container } = open();
    await screen.findByText("17 stops");
    const rail = within(container.querySelector("[data-rail]") as HTMLElement);
    expect(rail.getByText("Molecular biology")).toBeInTheDocument();
    expect(rail.getByText("Sequence analysis")).toBeInTheDocument();
    expect(rail.getAllByText("4 stops")).toHaveLength(3);
    expect(rail.getByText("3 stops")).toBeInTheDocument();
  });

  it("asks the API for the goal and the known set in the url", async () => {
    const stub = answering(SALMON);
    open("/route?goal=salmon&known=read-mapping");
    await screen.findByText("17 stops");
    expect(stub).toHaveBeenCalledWith(
      "/api/routes?goal=salmon&known=read-mapping",
      expect.anything(),
    );
  });

  it("says it is weaving while it waits", () => {
    vi.stubGlobal("fetch", () => new Promise(() => {}));
    open();
    expect(screen.getByText("Weaving your route…")).toBeInTheDocument();
  });

  it("prints the API's own sentence when a goal is gone", async () => {
    answering({ detail: "No topic with id 'zzz'. It may have been removed or renamed." }, 404);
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

  it("says there is no goal yet, with a way back to Start", () => {
    answering(SALMON);
    open("/route");
    expect(screen.getByText("No goal yet")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Start/ })).toHaveAttribute("href", "/");
  });

  it("switches to the list, keeping every stop", async () => {
    answering(SALMON);
    open();
    await userEvent.click(await screen.findByRole("button", { name: "List" }));
    expect(screen.getByRole("list", { name: "Every stop, in order" })).toBeInTheDocument();
    expect(screen.getAllByRole("listitem").length).toBeGreaterThanOrEqual(17);
  });

  it("groups the list by what can be done in any order", async () => {
    answering(SALMON);
    open("/route?goal=salmon&view=list");
    // Five of the six columns hold more than one stop; only the goal stands alone.
    expect(await screen.findAllByText("These can be done in any order")).toHaveLength(5);
  });
});

describe("the selected stop", () => {
  const reasonFor = (id: string) =>
    SALMON.stops.find((stop) => stop.id === "k-mers")?.needed_by.find((one) => one.id === id)
      ?.reason ?? "";

  it("asks you to pick one when none is selected", async () => {
    answering(SALMON);
    open();
    expect(await screen.findByText(/Pick a stop to see why it's on your route/)).toBeVisible();
  });

  it("fills the panel from a pasted ?stop=", async () => {
    answering(SALMON);
    open("/route?goal=salmon&stop=k-mers");
    expect(await screen.findByRole("heading", { level: 2, name: "k-mers" })).toBeVisible();
    const kmers = SALMON.stops.find((stop) => stop.id === "k-mers");
    expect(screen.getByText(kmers?.claim ?? "")).toBeInTheDocument();
    const panel = screen.getByRole("complementary");
    expect(panel).toHaveTextContent("Foundations");
    expect(panel).toHaveTextContent("8 min");
  });

  it("lists what it needs and what it unlocks", async () => {
    answering(SALMON);
    open("/route?goal=salmon&stop=k-mers");
    expect(await screen.findByText("Needs")).toBeInTheDocument();
    const panel = screen.getByRole("complementary");
    expect(panel).toHaveTextContent("Unlocks");
    // k-mers is needed by read mapping, and needs DNA and genes.
    expect(panel).toHaveTextContent("Mapping reads to a reference");
    expect(panel).toHaveTextContent("DNA and genes");
  });

  it("gives every stored reason the stop is on this route", async () => {
    answering(SALMON);
    open("/route?goal=salmon&stop=k-mers");
    expect(await screen.findByText("Why it's on this route")).toBeInTheDocument();
    expect(screen.getByText(reasonFor("read-mapping"))).toBeInTheDocument();
  });

  it("selects a stop into the url when the map is clicked", async () => {
    answering(SALMON);
    open();
    await userEvent.click(await screen.findByRole("button", { name: /k-mers/ }));
    expect(await screen.findByRole("heading", { level: 2, name: "k-mers" })).toBeVisible();
  });

  it("keeps the title and Open page in place while a long panel scrolls between them", async () => {
    answering(SALMON);
    open("/route?goal=salmon&stop=dna-and-genes");
    await screen.findByRole("heading", { level: 2, name: "DNA and genes" });
    const panel = screen.getByRole("complementary");
    const body = panel.querySelector("[data-panel-body]");
    expect(body).toHaveClass("lg:overflow-y-auto");
    expect(body).toHaveTextContent("Why it's on this route");
    expect(body).not.toHaveTextContent("Open page");
    expect(body).not.toContainElement(
      screen.getByRole("heading", { level: 2, name: "DNA and genes" }),
    );
  });

  it("follows the scroll as a card in the list view, rather than stretching down the list", async () => {
    answering(SALMON);
    open("/route?goal=salmon&view=list&stop=k-mers");
    await screen.findByRole("heading", { level: 2, name: "k-mers" });
    const panel = screen.getByRole("complementary");
    expect(panel).toHaveClass("lg:sticky", "lg:self-start");
  });

  it("stands beside the map at the map's height in the map view", async () => {
    answering(SALMON);
    open("/route?goal=salmon&stop=k-mers");
    await screen.findByRole("heading", { level: 2, name: "k-mers" });
    expect(screen.getByRole("complementary")).not.toHaveClass("lg:sticky");
  });

  it("offers Open page as the panel's main action, as the board's Continue", async () => {
    answering(SALMON);
    open("/route?goal=salmon&stop=k-mers");
    expect(await screen.findByRole("link", { name: "Open page" })).toHaveClass("bg-btn");
  });

  it("links Open page to the node, carrying the route", async () => {
    answering(SALMON);
    open("/route?goal=salmon&stop=k-mers");
    expect(await screen.findByRole("link", { name: "Open page" })).toHaveAttribute(
      "href",
      "/node/k-mers?goal=salmon",
    );
  });

  it("carries what is known to the node too", async () => {
    // The API echoes the known topics it was given; the page links with what it answered.
    answering({ ...SALMON, known: ["tpm"] });
    open("/route?goal=salmon&known=tpm&stop=k-mers");
    expect(await screen.findByRole("link", { name: "Open page" })).toHaveAttribute(
      "href",
      "/node/k-mers?goal=salmon&known=tpm",
    );
  });
});

describe("the route and the learner's evidence (M8.2 D2)", () => {
  const knownHere = async (node: string) => {
    const entry = entryOf(node, { kind: "known", source: "checks" });
    await (await learnerStore()).add([{ ...entry, owner: null, sent: false }]);
  };

  it("asks for the route with what the evidence knows, after the URL's own", async () => {
    await knownHere("read-mapping");
    const stub = answering(SALMON);
    open("/route?goal=salmon&known=tpm");
    await vi.waitFor(() =>
      expect(stub).toHaveBeenCalledWith(
        "/api/routes?goal=salmon&known=tpm&known=read-mapping",
        expect.anything(),
      ),
    );
  });

  it("links a stop with the URL's known only, never what the evidence added", async () => {
    await knownHere("read-mapping");
    answering({ ...SALMON, known: ["tpm", "read-mapping"] });
    open("/route?goal=salmon&known=tpm&stop=k-mers");
    await vi.waitFor(async () =>
      expect(await screen.findByRole("link", { name: "Open page" })).toHaveAttribute(
        "href",
        "/node/k-mers?goal=salmon&known=tpm",
      ),
    );
  });
});

describe("what comes next", () => {
  it("offers only the stops nothing blocks, at most four", async () => {
    answering(SALMON);
    open();
    expect(await screen.findByText("Next up")).toBeInTheDocument();
    const next = screen.getByRole("list", { name: "What you can start now" });
    const names = [...next.querySelectorAll("li")].map((item) => item.textContent ?? "");
    expect(names.length).toBeLessThanOrEqual(4);
    expect(names.join(" ")).toContain("DNA and genes");
    expect(names.join(" ")).toContain("Probability");
    expect(names.join(" ")).not.toContain("Salmon");
  });

  it("says how many stops each one unlocks", async () => {
    answering(SALMON);
    open();
    expect((await screen.findAllByText(/unlocks \d+ stops?/)).length).toBeGreaterThan(0);
  });

  it("says what each starting stop gives you, in its own words", async () => {
    answering(SALMON);
    open();
    const next = await screen.findByRole("list", { name: "What you can start now" });
    const dna = SALMON.stops.find((stop) => stop.id === "dna-and-genes");
    expect(within(next).getByText(dna?.claim ?? "")).toBeInTheDocument();
  });

  it("picks a starting stop on the map when its card is clicked", async () => {
    answering(SALMON);
    open();
    const next = await screen.findByRole("list", { name: "What you can start now" });
    await userEvent.click(within(next).getByRole("button", { name: /Probability/ }));
    expect(await screen.findByRole("heading", { level: 2, name: "Probability" })).toBeVisible();
  });

  it("no longer lists where lines meet: the map and the panel say it", async () => {
    answering(SALMON);
    open();
    await screen.findByText("Next up");
    expect(screen.queryByRole("heading", { name: "Where lines meet" })).not.toBeInTheDocument();
  });

  it("sits in the board's frame: a way home, and a way to change the goal", async () => {
    answering(SALMON);
    open();
    await screen.findByText("17 stops");
    expect(screen.getByRole("link", { name: "Home" })).toHaveAttribute("href", "/");
    await userEvent.click(screen.getByRole("button", { name: "More" }));
    expect(screen.getByRole("link", { name: "Change goal" })).toHaveAttribute("href", "/");
  });

  it("says how to read the map", async () => {
    answering(SALMON);
    open();
    expect(
      await screen.findByText(
        "Every line ends at your goal. Thin lines are extra needs. Stops at the same distance can be done in any order.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("Where lines meet", { selector: "li *, li" })).toBeInTheDocument();
  });

  it("lifts its panels, so dark mode has depth", async () => {
    answering(SALMON);
    const { container } = open("/route?goal=salmon&stop=k-mers");
    await screen.findByRole("heading", { level: 2, name: "k-mers" });
    const panels = container.querySelectorAll("main .rounded-panel");
    expect(panels.length).toBeGreaterThanOrEqual(4);
    for (const panel of panels) expect(panel).toHaveClass("elevated");
  });

  it("folds a long rail, and opens it on request", async () => {
    // Nine lines: more than the rail shows before it folds.
    const many = {
      ...SALMON,
      stops: SALMON.stops.map((stop, index) =>
        index < 9 ? { ...stop, region: { id: `region-${index}`, name: `Region ${index}` } } : stop,
      ),
    };
    answering(many);
    const { container } = open();
    await screen.findByText("17 stops");
    const rail = within(container.querySelector("[data-rail]") as HTMLElement);
    expect(rail.queryByText("Region 8")).not.toBeInTheDocument();
    await userEvent.click(rail.getByRole("button", { name: /more lines/ }));
    expect(rail.getByText("Region 8")).toBeInTheDocument();
    expect(rail.getByRole("button", { name: "Fewer lines" })).toHaveAttribute(
      "aria-expanded",
      "true",
    );
  });

  it("draws the rail's bars neutral, since nothing is settled yet", async () => {
    answering(SALMON);
    const { container } = open();
    await screen.findByText("17 stops");
    expect(container.querySelectorAll("[data-rail] .bg-line")).toHaveLength(0);
    expect(container.querySelectorAll("[data-rail] .bg-border-2")).toHaveLength(17);
  });

  const PLENTY = { ...SALMON, stops: SALMON.stops.map((stop) => ({ ...stop, exam: 4 })) };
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

  it("offers a self-test, and the rest behind More (M8.7)", async () => {
    const store = await learnerStore();
    await store.add([
      { ...entryOf("k-mers", { kind: "known", source: "checks" }), owner: null, sent: false },
    ]);
    const stub = answering(PLENTY);
    open("/route?goal=salmon&known=tpm");
    // The log is read, and the route asked again with what it adds.
    await vi.waitFor(() =>
      expect(stub).toHaveBeenCalledWith(
        "/api/routes?goal=salmon&known=tpm&known=k-mers",
        expect.anything(),
      ),
    );
    expect(await screen.findByRole("link", { name: "Test yourself" })).toHaveAttribute(
      "href",
      "/test?goal=salmon&known=tpm&new=1",
    );
    expect(screen.queryByRole("link", { name: "Change goal" })).toBeNull();
    await more();
    expect(screen.getByRole("link", { name: "Change goal" })).toHaveAttribute("href", "/");
    // The URL's own known, and never the log's (M8.3).
    expect(screen.getByRole("link", { name: "Skip what I know" })).toHaveAttribute(
      "href",
      "/placement?goal=salmon&known=tpm",
    );
    expect(screen.queryByRole("link", { name: "Start a new test" })).toBeNull();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("link", { name: "Change goal" })).toBeNull();
    expect(screen.getByRole("button", { name: "More" })).toHaveFocus();
  });

  it("continues a test left unfinished, and can start another", async () => {
    begun(false);
    answering(PLENTY);
    open();
    expect(await screen.findByRole("link", { name: "Continue your test" })).toHaveAttribute(
      "href",
      "/test?goal=salmon",
    );
    await more();
    expect(screen.getByRole("link", { name: "Start a new test" })).toHaveAttribute(
      "href",
      "/test?goal=salmon&new=1",
    );
  });

  it("offers a new test once the last is finished", async () => {
    begun(true);
    answering(PLENTY);
    open();
    expect(await screen.findByRole("link", { name: "Test yourself" })).toBeInTheDocument();
  });

  it("offers neither when no stop has the questions", async () => {
    answering(SALMON);
    open();
    await more();
    expect(screen.queryByRole("link", { name: "Skip what I know" })).toBeNull();
    expect(screen.queryByRole("link", { name: /test/i })).toBeNull();
  });

  it("asks for what was forgotten, and says why it is there (#549)", async () => {
    const store = await learnerStore();
    await store.add(
      (["known", "forgotten"] as const).map((kind, day) => ({
        ...entryOf(
          "k-mers",
          kind === "known" ? { kind, source: "checks" } : { kind },
          new Date(day * 1000),
          `00000000-0000-4000-8000-00000000000${day}`,
        ),
        owner: null,
        sent: false,
      })),
    );
    const alone = SALMON.stops.map((stop) =>
      stop.id === "k-mers" ? { ...stop, needed_by: [] } : stop,
    );
    const stub = answering({ ...SALMON, stops: alone });
    open("/route?goal=salmon&stop=k-mers");
    expect(await screen.findByText("It's one to go over again.")).toBeInTheDocument();
    expect(screen.queryByText(/It is your goal/)).toBeNull();
    await vi.waitFor(() =>
      expect(stub).toHaveBeenCalledWith(
        "/api/routes?goal=salmon&forgotten=k-mers",
        expect.anything(),
      ),
    );
  });
});
