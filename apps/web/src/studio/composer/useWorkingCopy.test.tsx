// The working copy (M6CO.2; part 8 spec, K5): the text is the browser's, the checks and the drawing
// the server's, asked as the author pauses; the last drawing that read stays while one is refused.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { queryKeys } from "../../api/queries";
import type { CheckedOut, DraftOut, StudioFigureOut } from "../../api/schema";
import { answering, sentEdit } from "../../test-kit";
import { setFigure } from "../workbench/edits";
import { useWorkingCopy } from "./useWorkingCopy";

afterEach(() => vi.unstubAllGlobals());

const FLOW =
  "component: flow\nalt: Reads become k-mers.\ndata:\n  nodes:\n    - {id: reads, label: reads}\n" +
  "    - {id: kmers, label: k-mers}\n  edges:\n    - {from: reads, to: kmers}\n";
const DATA = {
  nodes: [
    { id: "reads", label: "reads" },
    { id: "kmers", label: "k-mers" },
  ],
  edges: [{ from: "reads", to: "kmers" }],
};
const drawn = (alt: string, data: object = DATA): StudioFigureOut =>
  ({ stem: "flow", component: "flow", alt, data, derived: {}, source: null, text: "" }) as never;

/** The server, as far as these tests need it: the figure of a copy, or its problem. */
function server(text: string): CheckedOut {
  if (text.includes("to: kmrs")) {
    return {
      saves: false,
      problems: [
        { code: "CS1007", field: "data.edges[0].to", message: "no node is kmrs" },
      ] as never,
      warnings: [],
      figure: null,
    };
  }
  if (text.startsWith("component: [")) {
    return {
      saves: false,
      problems: [{ code: "CS1023", field: null, message: "is not valid YAML" }] as never,
      warnings: [],
      figure: null,
    };
  }
  const alt = /alt: (.*)\n/.exec(text)?.[1] ?? "";
  const data = /label: kmer[}\n]/.test(text)
    ? { ...DATA, nodes: [DATA.nodes[0], { id: "kmers", label: "kmer" }] }
    : DATA;
  const interact = text.includes("interact:") ? { task: "trace", spells: "ACG" } : undefined;
  return {
    saves: true,
    problems: [],
    warnings: [],
    figure: interact === undefined ? drawn(alt, data) : { ...drawn(alt, data), interact },
  };
}

function harness(initial: string | null) {
  const fake = answering({
    "POST /api/studio/drafts/d-1/edits set-figure dry-run": (init) => ({
      body: server(sentEdit(init).text as string),
    }),
  });
  const client = new QueryClient();
  client.setQueryData(queryKeys.draft("d-1"), { public_id: "d-1", revision: 3 } as DraftOut);
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  const editOf = (text: string) => setFigure("flow", text) as never;
  const hook = renderHook(() => useWorkingCopy(initial, { draftId: "d-1", editOf }), { wrapper });
  return { fake, result: hook.result, rerender: hook.rerender };
}

describe("the working copy", () => {
  it("asks the server, then draws what it read", async () => {
    const { fake, result } = harness(FLOW);
    await waitFor(() => expect(result.current.saves).toBe(true));
    expect(sentEdit(fake.mock.calls[0]?.[1])).toMatchObject({ kind: "set-figure", text: FLOW });
    expect(result.current.problems).toEqual([]);
    expect(result.current.lastGood?.component).toBe("flow");
    expect(result.current.changed).toBe(false);
  });

  it("keeps the last drawing that read while the server refuses a copy", async () => {
    const { result } = harness(FLOW);
    await waitFor(() => expect(result.current.saves).toBe(true));
    act(() =>
      result.current.edit([{ op: "set", path: ["data", "edges", 0, "to"], value: "kmrs" }]),
    );
    await waitFor(() =>
      expect(result.current.problems.map((p) => [p.code, p.path])).toEqual([
        ["CS1007", "data.edges[0].to"],
      ]),
    );
    expect(result.current.saves).toBe(false);
    expect(result.current.lastGood?.data).toEqual(DATA);
    expect(result.current.changed).toBe(true);
  });

  it("takes text typed as YAML, and a note from an edit", async () => {
    const { result } = harness(FLOW);
    act(() => result.current.edit([{ op: "remove", path: ["data", "edges", 0] }], "a note"));
    expect(result.current.note).toBe("a note");
    act(() => result.current.setText("component: [\n"));
    expect(result.current.text).toBe("component: [\n");
    expect(result.current.note).toBeNull();
    await waitFor(() => expect(result.current.problems[0]?.code).toBe("CS1023"));
  });

  it("keeps the drawing's data while only the alt text changes, so nothing is redrawn (#399)", async () => {
    const { result } = harness(FLOW);
    await waitFor(() => expect(result.current.saves).toBe(true));
    const data = result.current.lastGood?.data;
    act(() => result.current.edit([{ op: "set", path: ["alt"], value: "Reads, then k-mers." }]));
    await waitFor(() => expect(result.current.lastGood?.alt).toBe("Reads, then k-mers."));
    expect(result.current.lastGood?.data).toBe(data);
    act(() =>
      result.current.edit([{ op: "set", path: ["data", "nodes", 1, "label"], value: "kmer" }]),
    );
    await waitFor(() => expect(result.current.lastGood?.data).not.toBe(data));
  });

  it("draws the same object on a render that changed nothing (#399)", async () => {
    const { result, rerender } = harness(FLOW);
    await waitFor(() => expect(result.current.saves).toBe(true));
    const drawn = result.current.lastGood;
    rerender();
    expect(result.current.lastGood).toBe(drawn);
  });

  it("keeps a task's states drawn while the next copy is asked", async () => {
    const { result } = harness(`${FLOW}interact: {task: trace, spells: ACG}\n`);
    await waitFor(() => expect(result.current.asking).not.toBeNull());
    act(() => result.current.edit([{ op: "set", path: ["alt"], value: "Reads, then k-mers." }]));
    expect(result.current.checking).toBe(true);
    expect(result.current.asking).not.toBeNull();
  });

  it("starts empty for a new figure, and asks nothing until a component is chosen", () => {
    const { fake, result } = harness(null);
    expect(result.current.text).toBe("");
    expect(result.current.lastGood).toBeNull();
    expect(fake).not.toHaveBeenCalled();
  });
});
