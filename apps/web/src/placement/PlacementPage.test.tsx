import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ExamPoolOut, ExamQuestion, Level, RouteOut, StopOut } from "../api/schema";
import { OPTIONS } from "../figures/answer/answers.fixture";
import { entryOf } from "../learner/log";
import { learnerStore } from "../learner/shared";
import { answering, holding, renderAt, SIGNED_OUT } from "../test-kit.fixture";
import { PlacementPage } from "./PlacementPage";

// a is needed by b, b and c by the goal. c has no exam pool.
const stop = (id: string, level: Level, by: string[], exam = 0): StopOut => ({
  id,
  title: `Topic ${id}`,
  claim: "",
  level,
  minutes: 10,
  region: { id: "r", name: "R" },
  needed_by: by.map((to) => ({ id: to, title: to, level: "foundations", reason: "because" })),
  exam,
});
const A = stop("a", "first-steps", ["b"], 4);
const B = stop("b", "foundations", ["goal"], 4);
const C = stop("c", "foundations", ["goal"]);
const GOAL = { ...stop("goal", "intermediate", [], 4), title: "Salmon" };
const route = (stops: StopOut[], known: string[] = []): RouteOut => ({
  goals: ["goal"],
  known,
  stops,
  span: { lowest: "first-steps", highest: "intermediate" },
  minutes: stops.length * 10,
  missing_goals: [],
});

const question = (id: string): ExamQuestion => ({
  id,
  answer: {
    kind: "choice",
    options: [
      { text: "yes", right: true, misconception: "" },
      { text: "no", right: false, misconception: "A count" },
      { text: "maybe", right: false, misconception: "" },
    ],
  },
  title: "",
  claim: "",
  stem: [{ kind: "text", markdown: `Ask ${id}?\n` }],
  level: "foundations",
  rationale: "Because yes.",
});
const pool = (node: string): ExamPoolOut => ({
  questions: [1, 2, 3, 4].map((at) => question(`${node}${at}`)),
  level: "foundations",
  figures: [],
  images: [],
});

const API = {
  "GET /api/me": SIGNED_OUT,
  "GET /api/routes?goal=goal": { body: route([A, B, C, GOAL]) },
  "GET /api/routes?goal=goal&known=a": { body: route([B, C, GOAL], ["a"]) },
  "GET /api/routes?goal=goal&known=b": { body: route([C, GOAL], ["b"]) },
  "GET /api/routes?goal=goal&known=a&known=b": { body: route([C, GOAL], ["a", "b"]) },
  "GET /api/nodes/a/exam": { body: pool("a") },
  "GET /api/nodes/b/exam": { body: pool("b") },
};

const at = (path: string) =>
  renderAt(path, <Route path="/placement" element={<PlacementPage />} />);
const log = async () => (await learnerStore()).owned(null);
const routesAsked = (fake: ReturnType<typeof answering>) =>
  fake.mock.calls.map(([url]) => url).filter((url) => url.startsWith("/api/routes"));
const say = async (option: string) => {
  await userEvent.click(screen.getByRole("button", { name: option }));
  await userEvent.click(screen.getByRole("button", { name: "Check" }));
};

afterEach(() => vi.unstubAllGlobals());

describe("what do you already know?", () => {
  it("offers each level by its topics, and puts the one chosen in the URL", async () => {
    answering(API);
    at("/placement?goal=goal");
    await screen.findByRole("heading", { name: "What do you already know?" });
    expect(screen.getByRole("radio", { name: /First steps/ })).toBeInTheDocument();
    expect(screen.getByText("Topic a")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continue" })).toBeDisabled();
    await userEvent.click(screen.getByRole("radio", { name: /Foundations/ }));
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(await screen.findByText("Ask b1?")).toBeInTheDocument();
  });

  it("takes someone new to this straight to the route", async () => {
    answering({ ...API, "GET /api/routes?goal=goal&known=z": { body: route([A, B, C, GOAL]) } });
    at("/placement?goal=goal&known=z");
    await userEvent.click(await screen.findByRole("radio", { name: "I'm new to this" }));
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(screen.getByTestId("where").textContent).toBe("/route?goal=goal&known=z");
  });

  it.each(["First steps", "Foundations"])(
    "never makes anything known by choosing %s",
    async (level) => {
      answering(API);
      at("/placement?goal=goal");
      await userEvent.click(await screen.findByRole("radio", { name: new RegExp(level) }));
      await userEvent.click(screen.getByRole("button", { name: "Continue" }));
      await screen.findByText(/^Ask/);
      expect(await log()).toEqual([]);
    },
  );

  it("asks again when the URL's level is not one", async () => {
    answering(API);
    at("/placement?goal=goal&level=wizard");
    expect(await screen.findByText("What do you already know?")).toBeInTheDocument();
  });
});

describe("a topic, best of three", () => {
  it("is known at two right answers, to different questions, and the route is asked again", async () => {
    const fake = answering(API);
    at("/placement?goal=goal&level=foundations");
    await screen.findByText("Ask b1?");
    await say("yes");
    expect(await screen.findByText("Ask b2?")).toBeInTheDocument();
    expect((await log()).map((entry) => entry.kind)).toEqual(["answer"]);
    expect(routesAsked(fake)).toEqual(["/api/routes?goal=goal"]);
    await say("yes");
    expect(await screen.findByText("2 stops to go")).toBeInTheDocument();
    const kinds = (await log()).sort((x, y) => (x.at < y.at ? -1 : 1));
    expect(kinds.filter((entry) => entry.kind === "answer")).toHaveLength(2);
    expect(kinds.find((entry) => entry.kind === "known")).toMatchObject({
      node: "b",
      source: "placement",
    });
    expect(routesAsked(fake)).toEqual(["/api/routes?goal=goal", "/api/routes?goal=goal&known=b"]);
  });

  it("is kept at two wrong, with the misconceptions, and asks for no new route", async () => {
    const fake = answering(API);
    at("/placement?goal=goal&level=foundations");
    await screen.findByText("Ask b1?");
    await say("no");
    await screen.findByText("Ask b2?");
    await say("maybe");
    // b is kept; a, which nothing kept needs, is asked next.
    expect(await screen.findByText("Ask a1?")).toBeInTheDocument();
    const entries = await log();
    expect(entries.map((entry) => entry.kind)).toEqual(["answer", "answer"]);
    expect(entries.map((e) => e.kind === "answer" && e.misconception)).toEqual(
      expect.arrayContaining(["A count", null]),
    );
    expect(routesAsked(fake)).toHaveLength(1);
  });

  it("is kept by one I don't know, and what needs it is not asked", async () => {
    answering(API);
    at("/placement?goal=goal&level=first-steps");
    await screen.findByText("Ask a1?");
    await userEvent.click(screen.getByRole("button", { name: "I don't know" }));
    expect(await screen.findByText("4 stops to go")).toBeInTheDocument(); // b needs a
    expect(await log()).toMatchObject([{ kind: "unsure", v: 2, node: "a", check: "a1" }]);
  });

  it("never asks the same question twice in a sitting, whatever was answered before", async () => {
    const store = await learnerStore();
    const old = ["b2", "b3", "b4", "b2", "b3", "b4"].map((check, n) => ({
      ...entryOf(
        "b",
        { kind: "answer", check, right: false, hints: 0 },
        new Date(n),
        `00000000-0000-4000-8000-00000000000${n}`,
      ),
      owner: null,
      sent: false,
    }));
    await store.add(old);
    answering(API);
    at("/placement?goal=goal&level=foundations");
    await screen.findByText("Ask b1?");
    await say("yes");
    expect(await screen.findByText("Ask b2?")).toBeInTheDocument();
  });

  it("takes one answer from a double click", async () => {
    answering(API);
    at("/placement?goal=goal&level=foundations");
    await screen.findByText("Ask b1?");
    await userEvent.click(screen.getByRole("button", { name: "yes" }));
    await userEvent.dblClick(screen.getByRole("button", { name: "Check" }));
    expect(await screen.findByText("Ask b2?")).toBeInTheDocument();
    expect(await log()).toHaveLength(1);
  });

  it("does not let a double click's second click answer the next topic", async () => {
    answering(API);
    at("/placement?goal=goal&level=foundations");
    await screen.findByText("Ask b1?");
    fireEvent.click(screen.getByRole("button", { name: "I don't know" }), { detail: 1 });
    await screen.findByText("Ask a1?");
    fireEvent.click(screen.getByRole("button", { name: "I don't know" }), { detail: 2 });
    expect(screen.getByText("Ask a1?")).toBeInTheDocument();
    expect(await log()).toHaveLength(1);
  });

  it("moves on when the pool has run out since the route was asked", async () => {
    answering({
      ...API,
      "GET /api/nodes/b/exam": { body: { questions: [], figures: [], images: [] } },
    });
    at("/placement?goal=goal&level=foundations");
    expect(await screen.findByText("Ask a1?")).toBeInTheDocument();
    expect(await log()).toEqual([]);
  });

  it("gives no verdict, no reason, and never says placement", async () => {
    answering(API);
    at("/placement?goal=goal&level=foundations");
    await screen.findByText("Ask b1?");
    await say("no");
    await screen.findByText("Ask b2?");
    expect(document.body.textContent).not.toMatch(/placement|right|wrong|Because yes|A count/i);
  });

  it("waits for the new route before it asks anything else", async () => {
    const fake = answering(API);
    const answer = holding(fake, "GET /api/routes?goal=goal&known=a");
    at("/placement?goal=goal&level=first-steps");
    await screen.findByText("Ask a1?");
    await say("yes");
    await screen.findByText("Ask a2?");
    await say("yes");
    await waitFor(() => expect(routesAsked(fake)).toHaveLength(2));
    expect(screen.queryByText(/^Ask/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Check" })).toBeNull();
    answer({ body: route([B, C, GOAL], ["a"]) });
    expect(await screen.findByText("Ask b1?")).toBeInTheDocument();
  });
});

describe("the stops menu", () => {
  it("opens on request, says each stop's state, and closes on Escape and outside", async () => {
    answering(API);
    at("/placement?goal=goal&level=first-steps");
    await screen.findByText("Ask a1?");
    await say("yes");
    await screen.findByText("Ask a2?");
    await say("yes");
    await screen.findByText("Ask b1?");
    expect(screen.queryByText("Topic c")).toBeNull();
    const button = screen.getByRole("button", { name: "3 stops" });
    await userEvent.click(button);
    const [a, b, c] = within(screen.getByRole("list", { name: "Stops" })).getAllByRole("listitem");
    expect(a).toHaveTextContent("Topic a, known");
    expect(b).toHaveTextContent("Topic b, asking now");
    expect(c?.textContent).toBe("Topic c");
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("list", { name: "Stops" })).toBeNull();
    expect(button).toHaveFocus();
    await userEvent.click(button);
    await userEvent.click(screen.getByText("Ask b1?"));
    expect(screen.queryByRole("list", { name: "Stops" })).toBeNull();
  });

  it("does not call a stop known that was never asked about", async () => {
    answering(API);
    at("/placement?goal=goal&level=foundations");
    await screen.findByText("Ask b1?");
    await say("yes");
    await screen.findByText("Ask b2?");
    await say("yes");
    await screen.findByText("2 stops to go");
    await userEvent.click(screen.getByRole("button", { name: "2 stops" }));
    expect(screen.getByText("Topic a").closest("li")).toHaveTextContent("Topic a, not needed");
  });

  it("leaves out what the learner already knew", async () => {
    const store = await learnerStore();
    await store.add([
      { ...entryOf("a", { kind: "known", source: "checks" }), owner: null, sent: false },
    ]);
    answering(API);
    at("/placement?goal=goal&level=foundations");
    await screen.findByText("Ask b1?");
    await userEvent.click(screen.getByRole("button", { name: "3 stops" }));
    expect(screen.queryByText("Topic a")).toBeNull();
  });
});

describe("the end", () => {
  it("says what is left and what was skipped, and goes to the route with the URL's own known", async () => {
    answering({
      ...API,
      "GET /api/routes?goal=goal&known=z": { body: route([A, B, C, GOAL]) },
      "GET /api/routes?goal=goal&known=z&known=b": { body: route([C, GOAL], ["b"]) },
    });
    at("/placement?goal=goal&known=z&level=foundations");
    await screen.findByText("Ask b1?");
    await say("yes");
    await screen.findByText("Ask b2?");
    await say("yes");
    expect(await screen.findByText("2 stops to go")).toBeInTheDocument();
    expect(screen.getByText("2 skipped · about 20 min")).toBeInTheDocument();
    const href = "/route?goal=goal&known=z";
    expect(screen.getByRole("link", { name: "Go to your route" })).toHaveAttribute("href", href);
    expect(screen.getByRole("link", { name: "Close" })).toHaveAttribute("href", href);
  });

  it("says nothing of skipping when nothing was", async () => {
    answering(API);
    at("/placement?goal=goal&level=first-steps");
    await screen.findByText("Ask a1?");
    await userEvent.click(screen.getByRole("button", { name: "I don't know" }));
    await screen.findByText("4 stops to go");
    expect(screen.getByText("about 40 min")).toBeInTheDocument();
  });

  it("with nothing to ask, says so and points to the route", async () => {
    answering({ ...API, "GET /api/routes?goal=goal": { body: route([C, GOAL]) } });
    at("/placement?goal=goal");
    expect(
      await screen.findByText("There is nothing to skip on this route yet."),
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to your route" })).toBeInTheDocument();
  });

  it("with no goal, points to Start", async () => {
    answering(API);
    at("/placement");
    expect(await screen.findByText("No goal yet")).toBeInTheDocument();
  });
});

describe("when the API fails", () => {
  it("on a pool: says so, tries again, and keeps the way out", async () => {
    let broken = true;
    answering({
      ...API,
      "GET /api/nodes/b/exam": () =>
        broken ? { status: 500, body: {} } : { status: 200, body: pool("b") },
    });
    at("/placement?goal=goal&level=foundations");
    const again = await screen.findByRole("button", { name: "Try again" });
    expect(screen.getByRole("link", { name: "Go to your route" })).toBeInTheDocument();
    broken = false;
    await userEvent.click(again);
    expect(await screen.findByText("Ask b1?")).toBeInTheDocument();
  });

  it("on the new route: the answers are kept, and it can be asked again", async () => {
    let broken = true;
    answering({
      ...API,
      "GET /api/routes?goal=goal&known=b": () =>
        broken ? { status: 500, body: {} } : { status: 200, body: route([C, GOAL], ["b"]) },
    });
    at("/placement?goal=goal&level=foundations");
    await screen.findByText("Ask b1?");
    await say("yes");
    await screen.findByText("Ask b2?");
    await say("yes");
    const again = await screen.findByRole("button", { name: "Try again" });
    expect((await log()).some((entry) => entry.kind === "known")).toBe(true);
    broken = false;
    await userEvent.click(again);
    expect(await screen.findByText("2 stops to go")).toBeInTheDocument();
  });
});

describe("a seed for the sitting (M8.6)", () => {
  it("asks every pool with one seed, and keeps it when the page asks again", async () => {
    const fake = answering(API);
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={["/placement?goal=goal&level=foundations"]}>
          <PlacementPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await screen.findByText("Ask b1?");
    await act(() => client.refetchQueries());
    const seeds = fake.mock.calls
      .map(([url]) => new URL(url, "http://x"))
      .filter((url) => url.pathname.endsWith("/exam"))
      .map((url) => url.searchParams.get("seed"));
    expect(seeds.length).toBeGreaterThan(2); // a and b, each asked again
    expect(new Set(seeds).size).toBe(1);
    expect(seeds[0]).toMatch(/^\d{1,20}$/);
  });
});

describe("a pool that changes while it is read (M8.6)", () => {
  it("keeps the graphs with the question they were asked with", async () => {
    const [first, second] = OPTIONS;
    if (!first || !second) throw new Error("the fixture holds four graphs");
    const graphs = (figure: typeof first): ExamPoolOut => ({
      level: "foundations",
      questions: [
        {
          ...question("b1"),
          answer: {
            kind: "choice",
            options: [
              { text: "", right: true, misconception: "", figure: "b1--1" },
              { text: "", right: false, misconception: "", figure: "b1--2" },
            ],
          },
        },
        ...pool("b").questions.slice(1),
      ],
      figures: [
        { ...figure, stem: "b1--1" },
        { ...second, stem: "b1--2", alt: "the other graph" },
      ],
      images: [],
    });
    let served = { ...first, alt: "the graph as asked" };
    answering({ ...API, "GET /api/nodes/b/exam": () => ({ body: graphs(served) }) });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={["/placement?goal=goal&level=foundations"]}>
          <PlacementPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await screen.findByRole("button", { name: "the graph as asked" });
    served = { ...first, alt: "a graph drawn since" };
    await act(async () => {
      await client.refetchQueries();
      await new Promise((drawn) => setTimeout(drawn, 50));
    });
    expect(screen.getByRole("button", { name: "the graph as asked" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "a graph drawn since" })).toBeNull();
  });
});

describe("from the final review", () => {
  const number: ExamQuestion = {
    ...question("n1"),
    answer: { kind: "number", value: 0.8, tolerance: 0.001 },
  };
  const numbers = {
    ...API,
    "GET /api/nodes/b/exam": { body: { ...pool("b"), questions: [number, question("b2")] } },
  };

  it.each([["0,8"], ["0.8"], [" .8 "]])(
    "takes %j as it is typed, and Enter checks it",
    async (typed) => {
      answering(numbers);
      at("/placement?goal=goal&level=foundations");
      await userEvent.type(await screen.findByLabelText("Your answer"), `${typed}{Enter}`);
      expect(await screen.findByText("Ask b2?")).toBeInTheDocument();
      expect(await log()).toMatchObject([{ kind: "answer", check: "n1", right: true }]);
    },
  );

  it("asks for a number when what is typed is not one, and records nothing", async () => {
    answering(numbers);
    at("/placement?goal=goal&level=foundations");
    await userEvent.type(await screen.findByLabelText("Your answer"), "lots");
    await userEvent.click(screen.getByRole("button", { name: "Check" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Enter a number, such as 0.8");
    expect(screen.getByLabelText("Your answer")).toHaveValue("lots");
    expect(await log()).toEqual([]);
  });

  it("keeps the question and what is typed when a refresh fails behind it", async () => {
    let broken = false;
    answering({
      ...numbers,
      "GET /api/routes?goal=goal": () =>
        broken ? { status: 500, body: {} } : { body: route([A, B, C, GOAL]) },
      "GET /api/nodes/b/exam": () =>
        broken ? { status: 500, body: {} } : numbers["GET /api/nodes/b/exam"],
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={["/placement?goal=goal&level=foundations"]}>
          <PlacementPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await userEvent.type(await screen.findByLabelText("Your answer"), "0.8");
    broken = true;
    await act(async () => {
      await client.refetchQueries();
      await new Promise((drawn) => setTimeout(drawn, 50));
    });
    const pools = client.getQueryCache().findAll({ queryKey: ["exam", "b"] });
    expect(pools.map((pool) => pool.state.status)).toEqual(["error"]);
    expect(screen.getByLabelText("Your answer")).toHaveValue("0.8");
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
  });

  it("moves focus to the end, so it is heard when the stop count has not changed", async () => {
    answering(API);
    at("/placement?goal=goal&level=first-steps");
    await screen.findByText("Ask a1?");
    await userEvent.click(screen.getByRole("button", { name: "I don't know" }));
    expect(await screen.findByRole("heading", { name: "4 stops to go" })).toHaveFocus();
  });

  it("moves focus to the error that takes a question's place", async () => {
    answering({ ...API, "GET /api/nodes/a/exam": { status: 500, body: {} } });
    at("/placement?goal=goal&level=foundations");
    await screen.findByText("Ask b1?");
    await userEvent.click(screen.getByRole("button", { name: "I don't know" }));
    await screen.findByRole("button", { name: "Try again" });
    // The notice takes focus, and is said by it, so it is no alert as well (part 6's review).
    const notice = document.activeElement;
    expect(notice?.tagName).toBe("P");
    expect(notice).not.toHaveAttribute("role");
  });
});
