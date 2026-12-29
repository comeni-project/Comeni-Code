// The Problem tab (M6.8b spec, M6PB.1–M6PB.5), as the WorkbenchProblem and WorkbenchProblemNew
// boards draw it, through the real workbench page.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { parse } from "yaml";
import type { DraftNodeOut, DraftOut, NodeProblemOut } from "../../api/schema";
import { type Answer, answering, renderAt, sentEdit, signedInAs } from "../../test-kit.fixture";
import { DRAFT, NODE } from "../workbench/draft.fixture";
import { WorkbenchPage } from "../workbench/WorkbenchPage";
import { KITS, PROBLEM_TEXT } from "./kits.fixture";

afterEach(() => vi.unstubAllGlobals());

const CALLOUT = {
  kind: "callout" as const,
  callout: "misconception" as const,
  title: "Every edge appears once",
  markdown: "One edge.",
};
const WITH_PROBLEM: DraftNodeOut = {
  ...NODE,
  blocks: [...NODE.blocks, CALLOUT, { kind: "problem" }],
  problem: {
    text: PROBLEM_TEXT,
    title: "Construct a de Bruijn graph",
    rung: 3,
    statement: "Given a set of reads and an integer k, return the edges.\n",
    given: "k on the first line, then the reads, one per line",
    returns: 'edges as "A -> B", one per line, sorted, no duplicates',
    sample_dataset: "3\nACGTT\n",
    sample_output: "ACG -> CGT\n",
    hints: ["The same k-mer can come from many reads."],
    callouts: ["Every edge appears once"],
    kit: "de-bruijn-edges",
    size: 2482,
    rationale: "Each read adds the edges between its consecutive k-mers.",
    mistakes: [{ name: "duplicates", callout: "Every edge appears once" }],
  },
};
const WITHOUT: DraftNodeOut = { ...NODE, blocks: [...NODE.blocks, CALLOUT] };
const PUT = "POST /api/studio/drafts/d-1/edits set-problem";

function bench(
  node: DraftNodeOut,
  more: Record<string, Answer | ((init?: RequestInit) => Answer)> = {},
  draft: Partial<DraftOut> = {},
) {
  const fake = answering({
    "GET /api/me": signedInAs("author"),
    "GET /api/studio/drafts/d-1": { body: { ...DRAFT, ...draft, node } },
    "GET /api/studio/problem-kits": { body: KITS },
    [`${PUT} dry-run`]: (init) => ({ body: checkedProblem(String(sentEdit(init).text)) }),
    ...more,
  });
  renderAt(
    "/studio/drafts/d-1?tab=problem",
    <Route path="/studio/drafts/:id" element={<WorkbenchPage />} />,
  );
  return fake;
}
/** The server's dry run, as far as these tests need it (part 8 spec, K5): a param under its
 * minimum and a param the kit does not take, each under its field; else the text would save. */
function checkedProblem(text: string) {
  const file = parse(text) as { params?: Record<string, unknown> } | null;
  const params = file?.params ?? {};
  const problems = [
    ...(typeof params.k === "number" && params.k < 3
      ? [{ code: "CS1101", field: "params.k", message: "is less than 3" }]
      : []),
    ...("depth" in params
      ? [{ code: "CS1101", field: "params.depth", message: "depth is not allowed" }]
      : []),
  ].map((p) => ({ ...p, file: "problem.yaml", line: null, text: p.message }));
  return { saves: problems.length === 0, problems, warnings: [], figure: null, problem: null };
}
const sent = (fake: ReturnType<typeof answering>) =>
  fake.mock.calls
    .filter(([, init]) => !String(init?.body).includes('"dry_run":true'))
    .filter(([url, init]) => url === "/api/studio/drafts/d-1/edits" && init?.method === "POST")
    .map(([, init]) => sentEdit(init))
    .filter((edit) => edit.kind === "set-problem") as { revision: number; text: string }[];
const saved = (node: DraftNodeOut): Answer => ({
  body: { draft: { ...DRAFT, revision: 4, node }, warnings: [] },
});
/** Save once the server has said the text would save: it checks half a second after typing. */
async function saveProblem() {
  const button = screen.getByRole("button", { name: "Save problem" });
  await vi.waitFor(() => expect(button).toBeEnabled(), { timeout: 3000 });
  await userEvent.click(button);
}
/** As the server answers a save: the draft holding the file it was sent. */
const echoed =
  (node: DraftNodeOut) =>
  (init?: RequestInit): Answer => {
    const text = sentEdit(init).text as string;
    return saved({ ...node, problem: { ...(node.problem as NodeProblemOut), text } });
  };

describe("a node with no problem", () => {
  it("offers each kit with its sample, and starts a problem from one", async () => {
    bench(WITHOUT);
    const card = await screen.findByRole("region", { name: "de-bruijn-edges" });
    expect(within(card).getByText(/every edge of their de Bruijn graph/)).toBeTruthy();
    expect(within(card).getByText(/ACG -> CGT/)).toBeTruthy();
    await userEvent.click(within(card).getByRole("button", { name: "Start from this kit" }));
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.getByRole("button", { name: "Save problem" })).toBeDisabled();
  });
});

describe("a problem", () => {
  it("saves the file with only the edited line changed", async () => {
    const fake = bench(WITH_PROBLEM, { [PUT]: echoed(WITH_PROBLEM) });
    const title = await screen.findByLabelText("Title");
    await userEvent.clear(title);
    await userEvent.type(title, "Build a de Bruijn graph");
    await saveProblem();
    await vi.waitFor(() => expect(sent(fake)).toHaveLength(1));
    const [body] = sent(fake);
    expect(body?.revision).toBe(3);
    const before = PROBLEM_TEXT.split("\n");
    const after = (body?.text ?? "").split("\n");
    expect(after).toHaveLength(before.length);
    expect(after.filter((line, at) => line !== before[at])).toEqual([
      "title: Build a de Bruijn graph",
    ]);
    expect(
      await screen.findByText("Self-test · passed on the sample and seeds 0–19."),
    ).toBeTruthy();
  });

  it("flags a param out of bounds under it, and holds Save", async () => {
    bench(WITH_PROBLEM);
    const k = await screen.findByLabelText("k", { selector: "input[data-root='params']" });
    await userEvent.clear(k);
    await userEvent.type(k, "2");
    expect(
      (await screen.findAllByText("is less than 3", {}, { timeout: 3000 })).length,
    ).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Save problem" })).toBeDisabled();
  });

  it("puts a refusal's problems under their fields, and the rest above", async () => {
    bench(WITH_PROBLEM, {
      [PUT]: {
        status: 422,
        body: {
          detail: "The problem would not validate.",
          code: "CA0208",
          problems: [
            {
              file: "p/problem.yaml",
              line: null,
              field: "mistakes.duplicates",
              code: "CS1104",
              message:
                "mistakes.duplicates: seed 3: the mistake duplicates is not caught as itself",
              text: "CS1104 …",
            },
            {
              file: "p/problem.yaml",
              line: null,
              field: "kit",
              code: "CS1103",
              message: "kit: seed 4: the kit failed (boom)",
              text: "CS1103 …",
            },
          ],
        },
      },
    });
    const title = await screen.findByLabelText("Title");
    await userEvent.type(title, "!");
    await saveProblem();
    const row = await screen.findByRole("group", { name: "duplicates" });
    expect(within(row).getByText(/not caught as itself/)).toBeTruthy();
    expect(screen.getByRole("alert")).toHaveTextContent("the kit failed (boom)");
    expect(screen.getByLabelText("Title")).toHaveValue("Construct a de Bruijn graph!");
  });

  it("goes to Edit as YAML and back, keeping the text", async () => {
    bench(WITH_PROBLEM);
    await userEvent.click(await screen.findByRole("button", { name: "Edit as YAML" }));
    const area = screen.getByLabelText("problem.yaml");
    expect(area).toHaveValue(PROBLEM_TEXT);
    await userEvent.click(screen.getByRole("button", { name: "Back to the form" }));
    expect(screen.getByLabelText("Title")).toHaveValue("Construct a de Bruijn graph");
  });

  it("says in the YAML view what the server would refuse, so a disabled Save has its reason", async () => {
    bench(WITH_PROBLEM);
    await userEvent.click(await screen.findByRole("button", { name: "Edit as YAML" }));
    const area = screen.getByLabelText("problem.yaml");
    const text = PROBLEM_TEXT.replace(/\{k: \d+/, "{k: 2");
    await userEvent.clear(area);
    await userEvent.click(area);
    await userEvent.paste(text);
    expect(
      await screen.findByText(/params\.k: is less than 3/, {}, { timeout: 3000 }),
    ).toBeTruthy();
    expect(screen.getByRole("button", { name: "Save problem" })).toBeDisabled();
  });

  it("offers Reload when the draft moved on while typing", async () => {
    bench(WITH_PROBLEM, {
      [`${PUT} dry-run`]: {
        status: 409,
        body: { detail: "This draft has moved on.", code: "CA0203" },
      },
    });
    await userEvent.type(await screen.findByLabelText("Title"), "!");
    expect(await screen.findByRole("button", { name: "Reload" }, { timeout: 3000 })).toBeTruthy();
  });

  it("keeps a file the form cannot hold in YAML, with why", async () => {
    bench({
      ...WITH_PROBLEM,
      problem: {
        ...(WITH_PROBLEM.problem as NodeProblemOut),
        text: `${PROBLEM_TEXT}colour: red\n`,
      },
    });
    expect(await screen.findByText(/colour is a key the form does not show/)).toBeTruthy();
    expect(screen.getByLabelText("problem.yaml")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Back to the form" })).toBeNull();
  });

  it("asks before changing the kit, then takes the new kit's example", async () => {
    const fake = bench(WITH_PROBLEM, { [PUT]: saved(WITH_PROBLEM) });
    await userEvent.selectOptions(await screen.findByLabelText("Kit"), "count-kmers");
    expect(screen.getByText(/Change the kit\?/)).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Change the kit" }));
    expect(screen.getByLabelText("genome, longest")).toHaveValue("400");
    expect(screen.queryByRole("group", { name: "duplicates" })).toBeNull();
    await saveProblem();
    await vi.waitFor(() => expect(sent(fake)).toHaveLength(1));
    const text = sent(fake)[0]?.text ?? "";
    expect(text).toContain("kit: count-kmers");
    expect(text).not.toContain("mistakes:");
    expect(text).toContain("# the words a learner reads");
  });

  it("asks before removing the problem, then sends DELETE", async () => {
    const fake = bench(WITH_PROBLEM, {
      "POST /api/studio/drafts/d-1/edits remove-problem": saved(WITHOUT),
    });
    await userEvent.click(await screen.findByRole("button", { name: "Remove the problem" }));
    expect(
      screen.getByText(/Remove the problem and its block\? This can.t be undone in the draft\./),
    ).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Remove" }));
    await vi.waitFor(() =>
      expect(
        fake.mock.calls.some(([, init]) => init?.body && sentEdit(init).kind === "remove-problem"),
      ).toBe(true),
    );
    expect(await screen.findByRole("region", { name: "de-bruijn-edges" })).toBeTruthy();
  });

  it("is read-only on a submitted draft", async () => {
    bench(WITH_PROBLEM, {}, { state: "submitted" });
    expect(await screen.findByLabelText("Title")).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Save problem" })).toBeNull();
  });
});

it("Content's problem row opens the Problem tab", async () => {
  answering({
    "GET /api/me": signedInAs("author"),
    "GET /api/studio/drafts/d-1": { body: { ...DRAFT, node: WITH_PROBLEM } },
    "GET /api/studio/problem-kits": { body: KITS },
  });
  renderAt("/studio/drafts/d-1", <Route path="/studio/drafts/:id" element={<WorkbenchPage />} />);
  await userEvent.click(await screen.findByRole("link", { name: "Open in the Problem tab" }));
  expect(await screen.findByLabelText("Title")).toBeTruthy();
});

describe("unsaved edits (M6PB.5)", () => {
  const edited = async () => {
    const title = await screen.findByLabelText("Title");
    await userEvent.type(title, "!");
  };

  it("asks before another tab: Stay stays, Discard goes", async () => {
    bench(WITH_PROBLEM);
    await edited();
    await userEvent.click(screen.getByRole("tab", { name: "Settings" }));
    expect(screen.getByText("Save the problem first?")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Stay" }));
    expect(screen.getByLabelText("Title")).toHaveValue("Construct a de Bruijn graph!");
    await userEvent.click(screen.getByRole("tab", { name: "Settings" }));
    await userEvent.click(screen.getByRole("button", { name: "Discard" }));
    expect(screen.getByRole("tab", { name: "Settings" })).toHaveAttribute("aria-selected", "true");
  });

  it("Save in the confirm saves, then goes; a refused save stays with its problems", async () => {
    bench(WITH_PROBLEM, {
      [PUT]: {
        status: 422,
        body: {
          detail: "The problem would not validate.",
          code: "CA0208",
          problems: [
            {
              file: "p/problem.yaml",
              line: null,
              field: "kit",
              code: "CS1103",
              message: "kit: seed 4: the kit failed (boom)",
              text: "CS1103 …",
            },
          ],
        },
      },
    });
    await edited();
    await userEvent.click(screen.getByRole("tab", { name: "Settings" }));
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("the kit failed (boom)");
    expect(screen.getByRole("tab", { name: "Problem" })).toHaveAttribute("aria-selected", "true");
  });

  it("goes without asking once saved", async () => {
    bench(WITH_PROBLEM);
    await screen.findByLabelText("Title");
    await userEvent.click(screen.getByRole("tab", { name: "Settings" }));
    expect(screen.queryByText("Save the problem first?")).toBeNull();
  });

  it("asks before leaving the draft, in the problem's words", async () => {
    const ask = vi.spyOn(window, "confirm").mockReturnValue(false);
    answering({
      "GET /api/me": signedInAs("author"),
      "GET /api/studio/drafts/d-1": { body: { ...DRAFT, node: WITH_PROBLEM } },
      "GET /api/studio/problem-kits": { body: KITS },
    });
    renderAt(
      "/studio/drafts/d-1?tab=problem",
      <Route path="/studio/drafts/:id" element={<WorkbenchPage />} />,
    );
    await edited();
    // The workbench's own breadcrumb back to Drafts.
    await userEvent.click(screen.getByRole("link", { name: "Drafts" }));
    expect(ask).toHaveBeenCalledWith("Leave the problem? What you changed here is not saved.");
  });
});

describe("the review's fixes", () => {
  it("shows a refusal on params, which no field draws, above the form (#437)", async () => {
    bench(WITH_PROBLEM, {
      [PUT]: {
        status: 422,
        body: {
          detail: "The problem would not validate.",
          code: "CA0208",
          problems: [
            {
              file: "p/problem.yaml",
              line: null,
              field: "params",
              code: "CS1105",
              message: "params: seeds 0–19 give 3 different answers; at least 18 are needed",
              text: "CS1105 …",
            },
          ],
        },
      },
    });
    await userEvent.type(await screen.findByLabelText("Title"), "!");
    await saveProblem();
    // Drawn under the dataset's params, which it is about.
    expect(await screen.findByText(/at least 18 are needed/)).toBeTruthy();
  });

  it("shows a browser finding no field draws above the form, and names it (#437)", async () => {
    bench({
      ...WITH_PROBLEM,
      problem: {
        ...(WITH_PROBLEM.problem as NodeProblemOut),
        text: PROBLEM_TEXT.replace("errors: 0}\nsample", "errors: 0, depth: 2}\nsample"),
      },
    });
    // Checked by the server once the text differs from what is saved; here, as the tab opens.
    await userEvent.type(await screen.findByLabelText("Title"), "!");
    expect(await screen.findByText(/depth/, {}, { timeout: 3000 })).toBeTruthy();
  });

  it("says nothing passed once the text changes after a save (#440)", async () => {
    bench(WITH_PROBLEM, { [PUT]: echoed(WITH_PROBLEM) });
    const title = await screen.findByLabelText("Title");
    await userEvent.type(title, "!");
    await saveProblem();
    expect(await screen.findByText(/Self-test · passed/)).toBeTruthy();
    await userEvent.type(title, "?");
    expect(screen.queryByText(/Self-test · passed/)).toBeNull();
  });

  it("puts the focus in the tab confirm, and the inline confirms are announced (#441)", async () => {
    bench(WITH_PROBLEM);
    await userEvent.type(await screen.findByLabelText("Title"), "!");
    await userEvent.click(screen.getByRole("tab", { name: "Settings" }));
    expect(document.activeElement).toHaveTextContent("Save");
    await userEvent.click(screen.getByRole("button", { name: "Stay" }));
    await userEvent.click(screen.getByRole("button", { name: "Remove the problem" }));
    expect(screen.getByRole("status")).toHaveTextContent("Remove the problem and its block?");
  });
});
