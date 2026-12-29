// The composer's Interaction step (M6.6b spec, M6FA.6): the task written into the figure's file,
// the right answer and a wrong one computed and named, and every state drawn.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { queryKeys } from "../../api/queries";
import type { CheckedOut, DraftOut } from "../../api/schema";
import { ERROR_BUBBLE, TRACE_PATH } from "../../figures/answer/answers.fixture";
import type { Component } from "../../figures/schemas";
import { KIT } from "../../figures/served.fixture";
import { answering, sentEdit } from "../../test-kit.fixture";
import { setFigure } from "../editing/edits";
import { checkedFigure } from "./figureServer.fixture";
import { Interaction } from "./Interaction";
import { KitsContext } from "./kits";
import { StateStrip } from "./StateStrip";
import { useWorkingCopy } from "./useWorkingCopy";

const TEXT = `component: kmer-graph
alt: A de Bruijn graph of six 3-mers.
data:
  # four reads, one a branch
  reads:
    - {sequence: ACGTT}
    - {sequence: CGTTA}
    - {sequence: GTTAG}
    - {sequence: CGTC}
  k: 3
  highlight: path
  path: [1, 3]
`;
const PICK_TEXT = `component: graph-artifacts
alt: Tips and bubbles.
data:
  reads:
    - {sequence: ACGTTAGC}
    - {sequence: ACGTTAGC}
    - {sequence: ACGTCAGC}
    - {sequence: ACGTTAGG}
  k: 3
interact: {task: pick, artifact: bubble}
`;

afterEach(() => vi.unstubAllGlobals());

const editOf = (text: string) => setFigure("f", text) as never;

function Copy({ text, component }: { text: string; component: Component }) {
  const copy = useWorkingCopy(text, { draftId: "d-1", editOf });
  return (
    <>
      <Interaction copy={copy} component={component} />
      <pre data-testid="text">{copy.text}</pre>
      <span data-testid="codes">{copy.problems.map((p) => p.code).join(" ")}</span>
    </>
  );
}

/** The step over a working copy the fake server checks: as code-schema would, or as `server`
 * says, for a task's own checks (tested in Python, tests/figures/test_interact.py). */
function Harness({
  text,
  server = checkedFigure,
}: {
  text: string;
  server?: (text: string) => CheckedOut;
}) {
  answering({
    "POST /api/studio/drafts/d-1/edits dry-run": (init) => ({
      body: server(String(sentEdit(init).text)),
    }),
  });
  const client = new QueryClient();
  client.setQueryData(queryKeys.draft("d-1"), { public_id: "d-1", revision: 3 } as DraftOut);
  const component = text.startsWith("component: graph-artifacts")
    ? "graph-artifacts"
    : "kmer-graph";
  return (
    <QueryClientProvider client={client}>
      <KitsContext value={KIT}>
        <Copy text={text} component={component} />
      </KitsContext>
    </QueryClientProvider>
  );
}
const text = () => screen.getByTestId("text").textContent ?? "";

describe("Interaction", () => {
  it("writes the task into the file, keeping every other line, and draws nothing as the answer", async () => {
    render(<Harness text={TEXT} />);
    fireEvent.click(screen.getByRole("radio", { name: /Trace a path/ }));
    expect(text()).toContain("  # four reads, one a branch\n");
    expect(text()).toContain("interact:\n  task: trace\n  spells: ACGTT\n");
    expect(text()).toContain("  highlight: none\n");
    expect(screen.getByText(/highlight set to none/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("The path spells"), { target: { value: "ACGTTAG" } });
    expect(text()).toContain("  spells: ACGTTAG\n");
    // What the trace computes is the server's answer to the copy.
    expect(await screen.findByTestId("computed-right", {}, { timeout: 3000 })).toHaveTextContent(
      "ACG → CGT → GTT → TTA → TAG",
    );
    expect(screen.getByTestId("computed-wrong")).toHaveTextContent("ACG → CGT → GTC");
  });

  it("removes the task with Nothing", () => {
    render(<Harness text={PICK_TEXT} />);
    expect(screen.getByRole("radio", { name: /Pick a k-mer/ })).toBeChecked();
    fireEvent.click(screen.getByRole("radio", { name: /Nothing/ }));
    expect(text()).not.toContain("interact");
  });

  it("names under its field a task the server says the data does not fit", async () => {
    const said = "ACGTCAG needs TCA, which no read holds";
    const server = (sent: string): CheckedOut =>
      sent.includes("spells: ACGTCAG")
        ? {
            saves: false,
            problems: [{ code: "CS1030", field: "interact.spells", message: said }] as never,
            warnings: [],
            figure: null,
          }
        : checkedFigure(sent);
    render(<Harness text={TEXT} server={server} />);
    fireEvent.click(screen.getByRole("radio", { name: /Trace a path/ }));
    fireEvent.change(screen.getByLabelText("The path spells"), { target: { value: "ACGTCAG" } });
    expect(await screen.findByText(said, { exact: false }, { timeout: 3000 })).toBeInTheDocument();
    expect(screen.getByTestId("codes")).toHaveTextContent("CS1030");
    // Its control is described by the problem and marked invalid (part 6, D3).
    const spells = screen.getByLabelText("The path spells");
    expect(spells).toHaveAttribute("aria-invalid", "true");
    expect(spells).toHaveAccessibleDescription(new RegExp(said));
  });
});

describe("StateStrip", () => {
  it("draws the four states, each by the page's component", () => {
    const onDrawn = vi.fn();
    render(<StateStrip record={TRACE_PATH} onDrawn={onDrawn} />);
    for (const name of ["start", "midway", "wrong answer", "answered"]) {
      expect(screen.getByRole("figure", { name })).toBeInTheDocument();
    }
    expect(onDrawn).toHaveBeenLastCalledWith(4);
    expect(
      screen.getByRole("figure", { name: "midway" }).querySelectorAll("[data-order]"),
    ).toHaveLength(3);
  });

  it("counts a state that cannot be drawn", () => {
    const onDrawn = vi.fn();
    render(<StateStrip record={{ ...ERROR_BUBBLE, derived: {} }} onDrawn={onDrawn} />);
    expect(onDrawn).toHaveBeenLastCalledWith(0);
  });
});
