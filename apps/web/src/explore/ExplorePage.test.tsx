import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { NamedTrackOut } from "../api/schema";
import { type Event, entryOf } from "../learner/log";
import { learnerStore } from "../learner/shared";
import { answering, renderAt, SIGNED_OUT } from "../test-kit.fixture";
import { ExplorePage } from "./ExplorePage";
import { TOPICS, track } from "./topics.fixture";

const told = async (...events: [string, Event][]) =>
  (await learnerStore()).add(
    events.map(([node, event], n) => ({
      ...entryOf(node, event, new Date(Date.UTC(2026, 0, 1, 0, 0, n))),
      owner: null,
      sent: false,
    })),
  );
const KNOWN: Event = { kind: "known", source: "checks" };
const TRACKS = [track("Quantify", "salmon"), track("Read a table", "tpm")];

const at = (path = "/explore", tracks: NamedTrackOut[] = TRACKS) => {
  answering({
    "GET /api/me": SIGNED_OUT,
    "GET /api/explore": { body: { topics: TOPICS, tracks } },
  });
  return renderAt(path, <Route path="/explore" element={<ExplorePage />} />);
};
const topic = (name: string) => screen.findByRole("button", { name: new RegExp(`^${name}`) });
const cards = () =>
  within(screen.getByRole("list", { name: "Tracks" }))
    .getAllByRole("listitem")
    .map((card) => within(card).getByRole("heading").textContent);

afterEach(() => vi.unstubAllGlobals());

describe("Explore", () => {
  it("has the tracks, then every topic by subject", async () => {
    at();
    const biology = await screen.findByRole("region", { name: "Biology" });
    expect(within(biology).getAllByRole("button")).toHaveLength(2);
    await screen.findByRole("list", { name: "Tracks" });
    expect(cards()).toEqual(["Quantify", "Read a table"]);
    expect(screen.getByRole("heading", { name: "Topics 9" })).toBeInTheDocument();
    expect(screen.getByText("First steps → Intermediate · about 1 h 40 min")).toBeInTheDocument();
  });

  it("says nothing of tracks while there are none", async () => {
    at("/explore", []);
    await topic("DNA");
    expect(screen.queryByRole("heading", { name: /Tracks/ })).toBeNull();
  });

  it("says what is known, the track most known first, and goes on with one begun", async () => {
    await told(
      ["dna", KNOWN],
      ["splicing", KNOWN],
      ["tpm", { kind: "route", goals: ["tpm"], open: true }],
    );
    at();
    await waitFor(() => expect(cards()).toEqual(["Read a table", "Quantify"]));
    expect(screen.getByText("2 of 3 done")).toBeInTheDocument();
    expect(screen.getByText("First steps → Introductory · about 10 min left")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Continue Read a table" })).toHaveAttribute(
      "href",
      "/route?goal=tpm",
    );
    expect(screen.getByRole("link", { name: "Start Quantify" })).toHaveAttribute(
      "href",
      "/route?goal=salmon",
    );
    expect(await topic("DNA, known")).toBeInTheDocument();
  });

  it("shows six tracks, then all of them", async () => {
    at(
      "/explore",
      Array.from({ length: 8 }, (_, n) => track(`Track ${n}`, "tpm")),
    );
    await topic("DNA");
    await screen.findByRole("list", { name: "Tracks" });
    expect(cards()).toHaveLength(6);
    await userEvent.click(screen.getByRole("button", { name: "All 8 tracks" }));
    expect(cards()).toHaveLength(8);
  });

  it("narrows both by level, and no route's link knows of it", async () => {
    at();
    await userEvent.click(await screen.findByRole("button", { name: /^Intermediate 2/ }));
    expect(cards()).toEqual(["Quantify"]);
    expect(screen.getByRole("heading", { name: "Topics 2" })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Biology" })).toBeNull();
    expect(screen.getByRole("link", { name: "Start Quantify" })).toHaveAttribute(
      "href",
      "/route?goal=salmon",
    );
  });

  it("narrows both as words are typed, and reads them from the URL", async () => {
    const { unmount } = at();
    await userEvent.type(await screen.findByRole("searchbox"), "salmon");
    expect(cards()).toEqual(["Quantify"]);
    expect(screen.getByRole("heading", { name: "Topics 1" })).toBeInTheDocument();
    unmount();
    at("/explore?q=tpm&level=introductory");
    expect(await screen.findByRole("heading", { name: "Topics 1" })).toBeInTheDocument();
    expect(screen.getByRole("searchbox")).toHaveValue("tpm");
  });

  it("offers to build a route for words that find nothing", async () => {
    at("/explore?q=call%20variants");
    expect(await screen.findByRole("link", { name: /Build a route/ })).toHaveAttribute(
      "href",
      "/start?q=call+variants",
    );
  });

  it("takes a level or a topic it does not know for none", async () => {
    at("/explore?level=expert&topic=nowhere");
    expect(await screen.findByRole("heading", { name: "Topics 9" })).toBeInTheDocument();
  });
});

describe("a topic picked", () => {
  it("opens where it is, one at a time, and closes again", async () => {
    at();
    const em = await topic("The EM algorithm");
    await userEvent.click(em);
    expect(em).toHaveAttribute("aria-expanded", "true");
    const opened = screen.getByRole("group", { name: "The EM algorithm" });
    expect(opened).toHaveTextContent("What The EM algorithm is about.");
    expect(within(opened).getByRole("link", { name: "Build my route" })).toHaveAttribute(
      "href",
      "/route?goal=em",
    );
    expect(within(opened).getByRole("link", { name: "Open page" })).toHaveAttribute(
      "href",
      "/node/em",
    );
    expect(within(opened).getByRole("button", { name: "Likelihood" })).toBeInTheDocument();
    expect(within(opened).getByRole("button", { name: "Salmon" })).toBeInTheDocument();
    await userEvent.click(await topic("DNA"));
    expect(screen.queryByRole("group", { name: "The EM algorithm" })).toBeNull();
    await userEvent.click(await topic("DNA"));
    expect(screen.queryByRole("group", { name: "DNA" })).toBeNull();
  });

  it("leads to a topic the filter hides, by letting the filter go", async () => {
    at("/explore?level=intermediate&topic=em");
    const opened = await screen.findByRole("group", { name: "The EM algorithm" });
    await userEvent.click(within(opened).getByRole("button", { name: "Likelihood" }));
    expect(screen.getByRole("group", { name: "Likelihood" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Topics 9" })).toBeInTheDocument();
    expect(await topic("Likelihood")).toHaveFocus();
  });

  it("keeps the filter when it still shows where a link leads", async () => {
    at("/explore?level=intermediate&topic=em");
    const opened = await screen.findByRole("group", { name: "The EM algorithm" });
    await userEvent.click(within(opened).getByRole("button", { name: "Salmon" }));
    expect(screen.getByRole("heading", { name: "Topics 2" })).toBeInTheDocument();
  });
});

describe("from the review", () => {
  it("says the words are found at another level, and leads there", async () => {
    at("/explore?q=likelihood&level=advanced");
    expect(await screen.findByText(/Nothing at this level for/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Look at every level" }));
    expect(screen.getByRole("heading", { name: "Topics 1" })).toBeInTheDocument();
  });

  it("keeps the page when asking again fails", async () => {
    const answers = {
      "GET /api/me": SIGNED_OUT,
      "GET /api/explore": { body: { topics: TOPICS, tracks: TRACKS } },
    };
    vi.useFakeTimers({ shouldAdvanceTime: true });
    answering(answers);
    renderAt("/explore", <Route path="/explore" element={<ExplorePage />} />);
    await topic("DNA");
    const failing = answering({ ...answers, "GET /api/explore": { status: 502, body: {} } });
    await vi.advanceTimersByTimeAsync(61_000);
    document.dispatchEvent(new Event("visibilitychange", { bubbles: true }));
    await vi.waitFor(() => expect(failing).toHaveBeenCalledWith("/api/explore", expect.anything()));
    await vi.advanceTimersByTimeAsync(200);
    vi.useRealTimers();
    expect(await topic("DNA")).toBeInTheDocument();
  });

  it("brings the whole of a followed topic into view, and one the URL names", async () => {
    const scrolled = vi.fn(function (this: Element) {
      return this.tagName;
    });
    Element.prototype.scrollIntoView = scrolled as never;
    at("/explore?topic=em");
    const opened = await screen.findByRole("group", { name: "The EM algorithm" });
    expect(scrolled).toHaveReturnedWith("LI");
    expect(scrolled.mock.contexts[0]).toContainElement(opened);
    await userEvent.click(within(opened).getByRole("button", { name: "Likelihood" }));
    expect(scrolled).toHaveBeenCalledTimes(2);
    expect(scrolled.mock.contexts[1]).toContainElement(
      screen.getByRole("group", { name: "Likelihood" }),
    );
  });

  it("lets the words go too when a link leads past them", async () => {
    at("/explore?q=algorithm&topic=em");
    const opened = await screen.findByRole("group", { name: "The EM algorithm" });
    await userEvent.click(within(opened).getByRole("button", { name: "Likelihood" }));
    expect(screen.getByRole("searchbox")).toHaveValue("");
    expect(screen.getByRole("heading", { name: "Topics 9" })).toBeInTheDocument();
  });

  it("never lets the words into a route's link", async () => {
    at("/explore");
    await userEvent.type(await screen.findByRole("searchbox"), "salmon");
    expect(screen.getByRole("link", { name: "Start Quantify" })).toHaveAttribute(
      "href",
      "/route?goal=salmon",
    );
  });

  it("gives its own field the / shortcut", async () => {
    at();
    await topic("DNA");
    await userEvent.keyboard("/");
    expect(screen.getByRole("searchbox")).toHaveFocus();
  });

  it("shows no counts when only a track is found, and says one topic as one", async () => {
    at("/explore?q=lone", [track("Lone", "dna")]);
    expect(await screen.findByText("1 topic")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "All levels" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("1 track, 0 topics");
  });
});
