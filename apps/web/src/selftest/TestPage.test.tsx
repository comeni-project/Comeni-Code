import { act, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ExamQuestionOut, RouteOut, StopOut, TopicPoolOut } from "../api/schema";
import { entryOf } from "../learner/log";
import { learnerStore } from "../learner/shared";
import { EvidenceSync } from "../learner/useEvidence";
import { type Answer, answering, renderAt, SIGNED_OUT } from "../test-kit";
import { keepSitting, readSitting, type Sitting } from "./sitting";
import { TestPage } from "./TestPage";

// Five topics of four questions, then the goal, with none. Asking for 10 covers all five.
const IDS = ["a", "b", "c", "d", "e"];
const stop = (id: string, exam = 4): StopOut => ({
  id,
  title: `Topic ${id}`,
  claim: "",
  level: "foundations",
  minutes: 10,
  region: { id: "r", name: "R" },
  needed_by: [],
  exam,
});
const ROUTE: RouteOut = {
  goals: ["goal"],
  known: [],
  stops: [...IDS.map((id) => stop(id)), { ...stop("goal", 0), title: "Salmon" }],
  span: { lowest: "foundations", highest: "foundations" },
  minutes: 60,
  missing_goals: [],
};
const question = (id: string, seed: string): ExamQuestionOut => ({
  id,
  kind: "choice",
  title: "",
  claim: "",
  stem: [{ kind: "text", markdown: `Ask ${id} at ${seed}?\n` }],
  options: [
    { text: "yes", right: true, misconception: null },
    { text: "no", right: false, misconception: "A count" },
    { text: "maybe", right: false, misconception: null },
  ],
  answer: null,
  unit: null,
  tolerance: null,
  accept: [],
  exact: false,
  steps: null,
  level: "foundations",
  rationale: `Because ${id}.`,
});
const pools = (_: unknown, url: string): Answer => {
  const asked = new URL(url, "http://x").searchParams;
  const seed = asked.get("seed") ?? "";
  const body: TopicPoolOut[] = asked.getAll("node").map((node) => ({
    node,
    questions: [1, 2, 3, 4].map((n) => question(`${node}${n}`, seed)),
    figures: [],
    images: [],
  }));
  return { body };
};
const API = {
  "GET /api/me": SIGNED_OUT,
  "GET /api/routes?goal=goal": { body: ROUTE },
  "GET /api/exam": pools,
};
// With the reconciler beside it, as App mounts it.
const page = (
  <>
    <EvidenceSync />
    <TestPage />
  </>
);
const at = (path: string) => renderAt(path, <Route path="/test" element={page} />);
const log = async () => (await learnerStore()).owned(null);
const knows = async (...ids: string[]) =>
  (await learnerStore()).add(
    ids.map((id) => ({
      ...entryOf(id, { kind: "known", source: "checks" }, new Date(0)),
      owner: null,
      sent: false,
    })),
  );
const asked = async () => (await screen.findByText(/^Ask/)).textContent ?? "";
/** Answer what is asked: right, unless its topic is in `wrong`. */
async function answer(wrong: string[] = []) {
  const said = await asked();
  const topic = said.charAt(4);
  await userEvent.click(screen.getByRole("button", { name: wrong.includes(topic) ? "no" : "yes" }));
  await userEvent.click(screen.getByRole("button", { name: "Next" }));
  return said;
}
const start = async () => userEvent.click(await screen.findByRole("button", { name: "Start" }));

beforeEach(() => window.localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

describe("starting", () => {
  it("offers what is done so far first, then the whole route, by topics", async () => {
    await knows("a", "b", "c");
    answering(API);
    at("/test?goal=goal");
    expect(
      await screen.findByRole("radio", { name: /What I've done so far.*3 topics/ }),
    ).toBeChecked();
    expect(screen.getByRole("radio", { name: /The whole route.*5 topics/ })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "10 questions" })).toBeChecked();
    expect(screen.queryByRole("radio", { name: "20 questions" })).toBeNull(); // three fill twelve
    await userEvent.click(screen.getByRole("radio", { name: /The whole route/ }));
    expect(screen.getByRole("radio", { name: "20 questions" })).toBeInTheDocument();
  });

  it("offers only the whole route when nothing is known", async () => {
    answering(API);
    at("/test?goal=goal");
    expect(await screen.findByRole("radio", { name: /The whole route/ })).toBeChecked();
    expect(screen.queryByRole("radio", { name: /done so far/ })).toBeNull();
  });

  it("counts a topic the URL says is known", async () => {
    answering(API);
    at("/test?goal=goal&known=a");
    expect(await screen.findByRole("radio", { name: /done so far.*1 topic$/ })).toBeChecked();
  });

  it("says so when the route has nothing to test, and with no goal", async () => {
    const none = { ...ROUTE, stops: ROUTE.stops.map((one) => ({ ...one, exam: 2 })) };
    answering({ ...API, "GET /api/routes?goal=goal": { body: none } });
    at("/test?goal=goal");
    expect(
      await screen.findByText("There is nothing to test on this route yet."),
    ).toBeInTheDocument();
  });
});

describe("taking it", () => {
  it("asks one question a page, with no topic, no verdict and no count", async () => {
    answering(API);
    at("/test?goal=goal");
    await start();
    const first = await answer(IDS);
    expect(await asked()).not.toBe(first);
    expect(document.body.textContent).not.toMatch(/Topic|right|wrong|Because|A count|\d+ of \d+/);
    expect(await log()).toMatchObject([{ kind: "answer", right: false, misconception: "A count" }]);
  });

  it("asks for every pool in one request", async () => {
    const fake = answering(API);
    at("/test?goal=goal");
    await start();
    await asked();
    const urls = fake.mock.calls.map(([url]) => url).filter((url) => url.includes("/exam"));
    expect(urls).toHaveLength(1);
    expect(new URL(urls[0] as string, "http://x").searchParams.getAll("node").sort()).toEqual(IDS);
  });

  it("continues where it was after a reload, with the same drawing", async () => {
    answering(API);
    const { unmount } = at("/test?goal=goal");
    await start();
    await answer();
    await answer();
    const third = await asked();
    unmount();
    at("/test?goal=goal");
    expect(await asked()).toBe(third);
    expect(await log()).toHaveLength(2);
  });

  it("skips a question that is gone, and one left alone decides nothing", async () => {
    answering(API);
    const { unmount } = at("/test?goal=goal");
    await start();
    await asked();
    unmount();
    const [gone] = readSitting(null, ["goal"])?.picks ?? [];
    const thinner = (init: unknown, url: string): Answer => {
      const body = pools(init, url).body as TopicPoolOut[];
      return {
        body: body.map((pool) => ({
          ...pool,
          questions: pool.questions.filter((one) => one.id !== gone?.check),
        })),
      };
    };
    answering({ ...API, "GET /api/exam": thinner });
    at("/test?goal=goal");
    for (let n = 0; n < 9; n += 1) await answer();
    expect(await screen.findByText("4 solid")).toBeInTheDocument();
    const tested = (await log()).filter((entry) => entry.kind === "tested");
    expect(tested.map((entry) => entry.node)).not.toContain(gone?.node);
  });

  it("says when the pools cannot be had, and asks again", async () => {
    let broken = true;
    answering({
      ...API,
      "GET /api/exam": (init, url) => (broken ? { status: 500, body: {} } : pools(init, url)),
    });
    at("/test?goal=goal");
    await start();
    const again = await screen.findByRole("button", { name: "Try again" });
    broken = false;
    await userEvent.click(again);
    expect(await asked()).toMatch(/^Ask/);
  });
});

describe("the results", () => {
  /** A whole test: b wholly wrong, the rest right, then c's second answer unsure. */
  async function taken() {
    let seen = false;
    for (let n = 0; n < 10; n += 1) {
      const said = await asked();
      if (said.charAt(4) === "c" && !seen) {
        seen = true;
        await userEvent.click(screen.getByRole("button", { name: "I don't know" }));
        await waitFor(() => expect(screen.queryByText(said)).toBeNull());
      } else await answer(["b"]);
    }
  }

  it("come by topic, worst first, and change what is known, once", async () => {
    await knows("a", "b", "c");
    answering(API);
    at("/test?goal=goal");
    await userEvent.click(await screen.findByRole("radio", { name: /The whole route/ }));
    await start();
    await taken();
    expect(
      await screen.findByRole("heading", { name: "3 solid, 1 shaky, 1 not yet" }),
    ).toHaveFocus();
    const rows = within(screen.getByRole("list", { name: "Topics" })).getAllByRole("listitem");
    expect(rows.slice(0, 2).map((row) => row.textContent)).toEqual([
      expect.stringMatching(/^Topic b.*not yet/),
      expect.stringMatching(/^Topic c.*shaky/),
    ]);
    const entries = await log();
    const of = (kind: string) =>
      entries
        .filter((entry) => entry.kind === kind && entry.at > "1971")
        .map((entry) => entry.node)
        .sort();
    expect(of("tested")).toEqual(IDS);
    expect(of("known")).toEqual(["d", "e"]); // a was known, and stays so with nothing said
    expect(of("forgotten")).toEqual(["b"]);
    expect(entries.filter((entry) => entry.kind === "unsure")).toHaveLength(1);
  });

  it("show the answers of a topic when it is opened, and why", async () => {
    answering(API);
    at("/test?goal=goal&known=b&known=z");
    await userEvent.click(await screen.findByRole("radio", { name: /The whole route/ }));
    await start();
    await taken();
    const b = await screen.findByRole("button", { name: /Topic b/ });
    expect(screen.queryByText(/Because/)).toBeNull();
    await userEvent.click(b);
    expect(b).toHaveAttribute("aria-expanded", "true");
    expect(screen.getAllByText("You: no")).toHaveLength(2);
    expect(screen.getAllByText("Answer: yes")).toHaveLength(2);
    expect(screen.getAllByText(/Because b/)).toHaveLength(2);
    // What the test found not known is not called known by the links that leave.
    expect(screen.getByRole("link", { name: "Open Topic b" })).toHaveAttribute(
      "href",
      "/node/b?goal=goal&known=z",
    );
    expect(screen.getByRole("link", { name: "Go to your route" })).toHaveAttribute(
      "href",
      "/route?goal=goal&known=z",
    );
    await userEvent.click(screen.getByRole("button", { name: /Topic c/ }));
    expect(screen.getByText("You: I don't know")).toBeInTheDocument();
  });

  it("brings back a topic that was not known either, when it is not yet", async () => {
    answering(API);
    at("/test?goal=goal");
    await start();
    await taken();
    await screen.findByText("3 solid, 1 shaky, 1 not yet");
    const gone = (await log()).filter((entry) => entry.kind === "forgotten");
    expect(gone.map((entry) => entry.node)).toEqual(["b"]);
  });

  it("are there again on the way back, with nothing recorded twice", async () => {
    answering(API);
    const { unmount } = at("/test?goal=goal");
    await start();
    await taken();
    await screen.findByText("3 solid, 1 shaky, 1 not yet");
    const count = (await log()).length;
    unmount();
    at("/test?goal=goal");
    expect(await screen.findByText("3 solid, 1 shaky, 1 not yet")).toBeInTheDocument();
    await act(() => new Promise((settle) => setTimeout(settle, 50)));
    expect(await log()).toHaveLength(count);
  });

  it("Test again starts a new one, shaky first", async () => {
    answering(API);
    at("/test?goal=goal");
    await start();
    await taken();
    await userEvent.click(await screen.findByRole("link", { name: "Test again" }));
    await userEvent.click(await screen.findByRole("radio", { name: /The whole route/ }));
    await start();
    await asked();
    expect(readSitting(null, ["goal"])).toMatchObject({ done: false, answers: [] });
    expect(readSitting(null, ["goal"])?.topics[0]).toBe("c");
  });
});

describe("from the final review", () => {
  it("a tab left behind takes the other's place, and records nothing of its own", async () => {
    answering(API);
    at("/test?goal=goal");
    await start();
    await asked();
    const begun = readSitting(null, ["goal"]) as Sitting;
    const ahead: Sitting = {
      ...begun,
      answers: begun.picks.map((pick) => ({ ...pick, right: true, given: 0 })),
      done: true,
    };
    keepSitting(null, ["goal"], ahead); // another tab finished it
    await answer();
    expect(await screen.findByText("5 solid")).toBeInTheDocument();
    expect(await log()).toEqual([]);
    expect(readSitting(null, ["goal"])?.answers).toHaveLength(10);
  });

  it("an idle tab follows the one that is used", async () => {
    answering(API);
    at("/test?goal=goal");
    await start();
    const first = await asked();
    const begun = readSitting(null, ["goal"]) as Sitting;
    const [one] = begun.picks;
    if (!one) throw new Error("a test has questions");
    keepSitting(null, ["goal"], { ...begun, answers: [{ ...one, right: true, given: 0 }] });
    act(() => void window.dispatchEvent(new StorageEvent("storage")));
    expect(await asked()).not.toBe(first);
  });

  it("chooses what is done so far when the log arrives after the page", async () => {
    answering(API);
    at("/test?goal=goal");
    await screen.findByRole("radio", { name: /The whole route/ });
    await knows("a", "b", "c");
    act(() => new BroadcastChannel("code-learner").postMessage("changed"));
    expect(await screen.findByRole("radio", { name: /done so far/ })).toBeChecked();
  });

  it("Test again puts the keyboard on the new start", async () => {
    answering(API);
    at("/test?goal=goal");
    await start();
    for (let n = 0; n < 10; n += 1) await answer();
    await userEvent.click(await screen.findByRole("link", { name: "Test again" }));
    expect(await screen.findByRole("heading", { name: "Test yourself" })).toHaveFocus();
  });
});
