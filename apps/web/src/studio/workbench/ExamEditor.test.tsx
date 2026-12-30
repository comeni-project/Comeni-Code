import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ExamQuestion, FigureOut, StudioFigureOut } from "../../api/schema";
import { ERROR_BUBBLE } from "../../figures/answer/answers.fixture";
import { type Answer, type answering, holding, sentEdit } from "../../test-kit.fixture";
import { DRAFT, examQuestion, NODE } from "./draft.fixture";
import { renderPool } from "./examKit.fixture";

afterEach(() => vi.unstubAllGlobals());

const savedWith = (exam: ExamQuestion[]): Answer => ({
  body: { draft: { ...DRAFT, revision: 4, node: { ...NODE, exam } }, warnings: [] },
});
const writes = (fake: ReturnType<typeof answering>) =>
  fake.mock.calls.filter(([, init]) => (init?.method ?? "GET") !== "GET");
const bodyOf = async (fake: ReturnType<typeof answering>, kind: string) => {
  const sentAs = ([, i]: (typeof fake.mock.calls)[number]) => sentEdit(i).kind === kind;
  await vi.waitFor(() => expect(writes(fake).some(sentAs)).toBe(true));
  return sentEdit(writes(fake).find(sentAs)?.[1]);
};
/** Focus leaves the editor for the page's heading, as a person clicking away does. */
const leave = () => userEvent.click(screen.getByRole("heading", { level: 1 }));
const row = (title: string) => screen.getByRole("button", { name: new RegExp(`^${title},`) });

describe("ExamEditor", () => {
  it("leaving a changed question saves it with PUT (M4P.5)", async () => {
    const a = examQuestion("a", "draft");
    const fake = renderPool([a], {
      "POST /api/studio/drafts/d-1/edits update-exam-question": savedWith([
        { ...a, title: "Count the edges" },
      ]),
    });
    const title = await screen.findByLabelText("Title");
    await userEvent.clear(title);
    await userEvent.type(title, "Count the edges");
    await leave();
    const body = await bodyOf(fake, "update-exam-question");
    expect(body.revision).toBe(3);
    expect(body.question).toMatchObject({
      id: "a",
      title: "Count the edges",
      stem: [{ kind: "text", markdown: "What is a?\n" }],
    });
  });

  it("choosing another question saves this one even with no blur, as Safari gives none (#268)", async () => {
    const a = examQuestion("a", "draft");
    const fake = renderPool([a, examQuestion("b", "draft")], {
      "POST /api/studio/drafts/d-1/edits update-exam-question": savedWith([
        { ...a, title: "Kept" },
        examQuestion("b", "draft"),
      ]),
    });
    fireEvent.change(await screen.findByLabelText("Title"), { target: { value: "Kept" } });
    fireEvent.click(row("Question b"));
    expect((await bodyOf(fake, "update-exam-question")).question.title).toBe("Kept");
    await vi.waitFor(() => expect(row("Question b")).toHaveAttribute("aria-current", "true"));
  });

  it("leaving an unchanged question sends nothing", async () => {
    const fake = renderPool([examQuestion("a", "draft")]);
    await userEvent.click(await screen.findByLabelText("Title"));
    await leave();
    expect(writes(fake)).toEqual([]);
  });

  it("a new question is sent with POST, then selected by its id", async () => {
    vi.spyOn(crypto, "getRandomValues").mockImplementationOnce((bytes) => bytes); // all zeros
    const made = { ...examQuestion("k-mers-q-aaaaaaaa", "draft", "choice"), title: "Which mark?" };
    const fake = renderPool([], {
      "POST /api/studio/drafts/d-1/edits add-exam-question": savedWith([made]),
    });
    await userEvent.click(await screen.findByRole("button", { name: "+ New" }));
    await userEvent.type(screen.getByLabelText("Title"), "Which mark?");
    await userEvent.type(screen.getByLabelText("Stem block 1"), "Which mark does it leave?");
    await userEvent.type(screen.getByLabelText("Option A"), "A bubble");
    await userEvent.type(screen.getByLabelText("Option B"), "A tip");
    await userEvent.type(screen.getByLabelText("Misconception of option B"), "an end");
    await userEvent.type(screen.getByLabelText("Option C"), "A clean path");
    await userEvent.click(screen.getByLabelText("Option C is plain on purpose"));
    await userEvent.type(screen.getByLabelText(/^Rationale/), "A bubble.");
    await leave();
    const body = await bodyOf(fake, "add-exam-question");
    expect(body.question).toMatchObject({
      id: "k-mers-q-aaaaaaaa",
      answer: { kind: "choice" },
      title: "Which mark?",
      stem: [{ kind: "text", markdown: "Which mark does it leave?\n" }],
      rationale: "A bubble.",
    });
    expect(body.question.answer.options[2]).toMatchObject({ text: "A clean path", plain: true });
    await vi.waitFor(() => expect(row("Which mark\\?")).toHaveAttribute("aria-current", "true"));
    expect(screen.getByText("Q1 · choice")).toBeInTheDocument();
  });

  it("+ New while the last new question is saving names the next one after it (#268)", async () => {
    const made = { ...examQuestion("k-mers-q1", "draft", "choice"), title: "First" };
    const fake = renderPool([]);
    const release = holding(fake, "POST /api/studio/drafts/d-1/edits add-exam-question");
    await userEvent.click(await screen.findByRole("button", { name: "+ New" }));
    await userEvent.type(screen.getByLabelText("Title"), "First");
    await userEvent.click(screen.getByRole("button", { name: "+ New" }));
    release(savedWith([made]));
    expect(await screen.findByRole("button", { name: /^First,/ })).toHaveAttribute(
      "aria-current",
      "false",
    );
    expect(row("New question")).toHaveAttribute("aria-current", "true");
    expect(screen.getByLabelText("Title")).toHaveValue("");
    expect(screen.getByText("Q2 · choice")).toBeInTheDocument();
  });

  it("an untouched new question is dropped (Review Focus 3)", async () => {
    const fake = renderPool([examQuestion("a", "draft")]);
    await userEvent.click(await screen.findByRole("button", { name: "+ New" }));
    expect(screen.getByText("Q2 · choice")).toBeInTheDocument();
    await userEvent.click(row("Question a"));
    await vi.waitFor(() => expect(row("Question a")).toHaveAttribute("aria-current", "true"));
    expect(screen.queryByText("Q2 · choice")).toBeNull();
    expect(writes(fake)).toEqual([]);
  });

  it("a refused save keeps the question selected and the text typed (Review Focus 2)", async () => {
    renderPool([examQuestion("a", "draft"), examQuestion("b", "draft")], {
      "POST /api/studio/drafts/d-1/edits update-exam-question": {
        status: 422,
        body: {
          detail: "The draft would not read.",
          code: "CA0208",
          problems: [
            {
              code: "CS0815",
              field: "exam",
              file: "exam.yaml",
              line: 2,
              message: "x",
              text: "The exam question a has no title.",
              question: "a",
            },
          ],
        },
      },
    });
    await userEvent.clear(await screen.findByLabelText("Title"));
    await userEvent.click(row("Question b"));
    expect(await screen.findByText("The exam question a has no title.")).toBeInTheDocument();
    expect(row("Question a")).toHaveAttribute("aria-current", "true");
    expect(screen.getByLabelText("Title")).toHaveValue("");
  });

  it("edits the stem as blocks: add a sequence, move it up, delete the text", async () => {
    const a = examQuestion("a", "draft");
    const fake = renderPool([a], {
      "POST /api/studio/drafts/d-1/edits update-exam-question": savedWith([a]),
    });
    await userEvent.click(
      await screen.findByRole("button", { name: "Add a sequence to the stem" }),
    );
    await userEvent.type(screen.getByLabelText("Stem block 2"), "ACGT");
    await userEvent.click(screen.getByRole("button", { name: "Move stem block 2 up" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete stem block 2" }));
    await leave();
    expect((await bodyOf(fake, "update-exam-question")).question.stem).toEqual([
      { kind: "sequence", letters: "ACGT\n" },
    ]);
  });

  it("a stem gains a math block, drawn and sent (M6MX.4)", async () => {
    const a = examQuestion("a", "draft");
    const fake = renderPool([a], {
      "POST /api/studio/drafts/d-1/edits update-exam-question": savedWith([a]),
    });
    await userEvent.click(
      await screen.findByRole("button", { name: "Add a math block to the stem" }),
    );
    await userEvent.click(screen.getByLabelText("Stem block 2"));
    await userEvent.paste("x^2");
    expect(document.querySelector(".katex-display")).not.toBeNull();
    await leave();
    const stem = (await bodyOf(fake, "update-exam-question")).question.stem;
    expect(stem.at(-1)).toEqual({ kind: "math", tex: "x^2\n" });
  });

  it("a stem's figure shows by its file, its caption edited, and is sent whole (#369)", async () => {
    const figure = {
      kind: "figure",
      file: "two-transcripts",
      caption: "Reads and lengths.\n",
    } as const;
    const a = { ...examQuestion("a", "draft"), stem: [examQuestion("a", "draft").stem[0], figure] };
    const fake = renderPool([a as ExamQuestion], {
      "POST /api/studio/drafts/d-1/edits update-exam-question": savedWith([a as ExamQuestion]),
    });
    expect(
      await screen.findByText("two-transcripts", { selector: ".font-mono" }),
    ).toBeInTheDocument();
    const caption = screen.getByLabelText("Stem block 2 caption");
    await userEvent.clear(caption);
    await userEvent.type(caption, "Two transcripts.");
    await leave();
    expect((await bodyOf(fake, "update-exam-question")).question.stem).toEqual([
      { kind: "text", markdown: "What is a?\n" },
      { kind: "figure", file: "two-transcripts", caption: "Two transcripts.\n" },
    ]);
  });

  it("a stem's figure opens in the composer, the question saved first (M6CO.1)", async () => {
    const figure = { kind: "figure", file: "two-transcripts", caption: "Reads.\n" } as const;
    const a = { ...examQuestion("a", "draft"), stem: [examQuestion("a", "draft").stem[0], figure] };
    const fake = renderPool([a as ExamQuestion], {
      "POST /api/studio/drafts/d-1/edits update-exam-question": savedWith([a as ExamQuestion]),
    });
    const caption = await screen.findByLabelText("Stem block 2 caption");
    await userEvent.clear(caption);
    await userEvent.type(caption, "Reads. Again.");
    await userEvent.click(screen.getByRole("button", { name: "Edit in the composer" }));
    expect(await screen.findByTestId("where")).toHaveTextContent(
      "/studio/drafts/d-1/figures/two-transcripts",
    );
    expect((await bodyOf(fake, "update-exam-question")).question.stem.at(-1).caption).toBe(
      "Reads. Again.\n",
    );
  });

  it("delete question asks first, sends DELETE and opens the first left", async () => {
    const b = examQuestion("b", "draft");
    const fake = renderPool([examQuestion("a", "draft"), b], {
      "POST /api/studio/drafts/d-1/edits delete-exam-question": savedWith([b]),
    });
    await userEvent.click(await screen.findByRole("button", { name: "Delete question" }));
    const confirm = screen.getByText("Delete this question?").parentElement as HTMLElement;
    await userEvent.click(within(confirm).getByRole("button", { name: "Delete" }));
    await vi.waitFor(() => expect(writes(fake)).toHaveLength(1));
    await vi.waitFor(() => expect(row("Question b")).toHaveAttribute("aria-current", "true"));
  });

  it("asking to delete keeps focus in the editor, so leaving afterwards still saves (#268)", async () => {
    renderPool([examQuestion("a", "draft")]);
    await userEvent.click(await screen.findByRole("button", { name: "Delete question" }));
    expect(screen.getByRole("button", { name: "Cancel" })).toHaveFocus();
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.getByRole("button", { name: "Delete question" })).toHaveFocus();
  });

  it("a draft not open shows the question and edits nothing", async () => {
    renderPool([examQuestion("a", "draft")], {}, { state: "submitted" });
    expect(await screen.findByLabelText("Title")).toBeDisabled();
    expect(screen.getByLabelText(/^Rationale/)).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Delete question" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Add a text block to the stem" })).toBeNull();
  });
});

describe("an exam question answered by a figure (M6.6b spec, M6FA.7)", () => {
  const studio = (f: FigureOut): StudioFigureOut => ({ ...f, text: `component: ${f.component}\n` });
  it("writes the chosen figure as its stem's one figure block", async () => {
    const question = examQuestion("a", "draft");
    const fake = renderPool(
      [question],
      { "POST /api/studio/drafts/d-1/edits update-exam-question": savedWith([question]) },
      {
        node: { ...NODE, exam: [question], figures: [studio(ERROR_BUBBLE)] },
      },
    );
    await userEvent.click(await screen.findByRole("button", { name: /^Question a,/ }));
    await userEvent.click(screen.getByRole("radio", { name: "Figure" }));
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Answered by" }),
      "error-bubble",
    );
    expect(screen.getByTestId("figure-answer-computed")).toHaveTextContent(
      "right: GTC or TCA or CAG",
    );
    await leave();
    const body = await bodyOf(fake, "update-exam-question");
    expect(body.question.answer.kind).toBe("figure");
    expect(body.question.stem.at(-1)).toEqual({
      kind: "figure",
      file: "error-bubble",
      caption: "The figure the question is answered by.\n",
    });
  });
});
