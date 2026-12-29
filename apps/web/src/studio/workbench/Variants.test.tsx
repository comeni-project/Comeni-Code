import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ExamPoolOut, ExamQuestion, QuestionKitOut } from "../../api/schema";
import { type answering, sentEdit } from "../../test-kit.fixture";
import { DRAFT, examQuestion, NODE } from "./draft.fixture";
import { renderPool } from "./examKit.fixture";

afterEach(() => vi.unstubAllGlobals());

const span = (minimum: number, maximum: number) => ({
  type: "array",
  minItems: 2,
  maxItems: 2,
  items: { type: "integer", minimum, maximum },
});
const KITS: QuestionKitOut[] = [
  {
    name: "kmer-count",
    kind: "number",
    about: "A read's length and k.",
    slots: ["length", "k"],
    params_schema: { type: "object", properties: { length: span(4, 200), k: span(2, 50) } },
    example: { length: [8, 20], k: [3, 6] },
  },
  {
    name: "graph-artifact",
    kind: "choice",
    about: "Four graphs.",
    slots: ["k"],
    params_schema: {
      type: "object",
      properties: {
        asks: { type: "string", enum: ["bubble", "tip"] },
        k: { type: "integer", minimum: 3, maximum: 5 },
      },
    },
    example: { asks: "bubble", k: 3 },
  },
];
const varied = (id: string): ExamQuestion => ({
  ...examQuestion(id, "draft"),
  answer: {
    kind: "varied",
    kit: "kmer-count",
    params: { length: [8, 20], k: [3, 6] },
    answers: "number",
  },
});
const drawn = (said: string, answer: number): { body: ExamPoolOut } => ({
  body: {
    questions: [
      {
        id: "a",
        answer: { kind: "number", value: answer },
        title: "",
        claim: "",
        stem: [{ kind: "text", markdown: `${said}\n` }],
        level: "foundations",
        rationale: "",
      },
    ],
    level: "foundations",
    figures: [],
    images: [],
  },
});
const API = {
  "GET /api/studio/question-kits": { body: KITS },
  "GET /api/studio/drafts/d-1/exam/a/drawn?seed=0": drawn("How many 3-mers in 8 bases?", 6),
  "GET /api/studio/drafts/d-1/exam/a/drawn?seed=1": drawn("How many 5-mers in 12 bases?", 8),
};
const saved = (exam: ExamQuestion[]) => ({
  body: { draft: { ...DRAFT, revision: 4, node: { ...NODE, exam } }, warnings: [] },
});
const leave = () => userEvent.click(screen.getByRole("heading", { level: 1 }));
const sentBy = async (fake: ReturnType<typeof answering>) => {
  const put = () =>
    fake.mock.calls.filter(([, init]) => init?.method === "POST" && init.body).at(-1);
  await vi.waitFor(() => expect(put()).toBeDefined());
  return sentEdit(put()?.[1]).question;
};

describe("varying a question (M8.6 V6)", () => {
  it("starts from a kit of the question's kind, and its example, in place of the answer", async () => {
    const a = examQuestion("a", "draft", "number");
    const fake = renderPool([a], {
      ...API,
      "POST /api/studio/drafts/d-1/edits update-exam-question": saved([varied("a")]),
    });
    await userEvent.click(await screen.findByRole("button", { name: "Vary this question" }));
    expect(screen.getByLabelText("Kit")).toHaveValue("kmer-count");
    expect(screen.getByLabelText("length, shortest")).toHaveValue("8");
    expect(screen.getByText("{{length}}")).toBeInTheDocument();
    expect(screen.getByText("{{answer}}")).toBeInTheDocument();
    expect(screen.queryByLabelText("Answer")).toBeNull();
    fireEvent.change(screen.getByLabelText("k, longest"), { target: { value: "5" } });
    await leave();
    expect(await sentBy(fake)).toMatchObject({
      title: a.title,
      answer: {
        kind: "varied",
        kit: "kmer-count",
        params: { length: [8, 20], k: [3, 5] },
        answers: "number",
      },
    });
  });

  it("changes the kind with the kit, and offers a param's own choices", async () => {
    renderPool([varied("a")], API);
    await userEvent.selectOptions(await screen.findByLabelText("Kit"), "graph-artifact");
    const asks = screen.getByLabelText("asks");
    expect(
      within(asks)
        .getAllByRole("option")
        .map((o) => o.textContent),
    ).toEqual(["bubble", "tip"]);
    expect(screen.queryByText("{{answer}}")).toBeNull(); // a choice's answer is an option
  });

  it("gives the written answer back when the author changes their mind", async () => {
    const a: ExamQuestion = {
      ...examQuestion("a", "draft", "number"),
      answer: { kind: "number", value: 42 },
    };
    const fake = renderPool([a], {
      ...API,
      "POST /api/studio/drafts/d-1/edits update-exam-question": saved([a]),
    });
    await userEvent.click(await screen.findByRole("button", { name: "Vary this question" }));
    await userEvent.click(screen.getByRole("button", { name: "Write the answer instead" }));
    expect(screen.getByLabelText("Answer")).toHaveValue("42");
    await userEvent.type(screen.getByLabelText("Title"), "!");
    await leave();
    const sent = await sentBy(fake);
    expect(sent).toMatchObject({ answer: { kind: "number", value: 42 }, title: `${a.title}!` });
  });

  it("previews the saved question as the server draws it, and shows another", async () => {
    renderPool([varied("a")], API);
    const preview = await screen.findByRole("tabpanel", { name: "Preview as in a test" });
    expect(await within(preview).findByText("How many 3-mers in 8 bases?")).toBeInTheDocument();
    expect(within(preview).getByText("Answer: 6")).toBeInTheDocument();
    await userEvent.click(within(preview).getByRole("button", { name: "Show another" }));
    expect(await within(preview).findByText("How many 5-mers in 12 bases?")).toBeInTheDocument();
    expect(within(preview).getByText("Answer: 8")).toBeInTheDocument();
  });

  it("draws nothing for a question that varies only in the editor so far", async () => {
    renderPool([examQuestion("a", "draft", "number")], API);
    await userEvent.click(await screen.findByRole("button", { name: "Vary this question" }));
    const preview = screen.getByRole("tabpanel", { name: "Preview as in a test" });
    expect(within(preview).getByText("Drawn once saved.")).toBeInTheDocument();
    expect(within(preview).queryByRole("button", { name: "Show another" })).toBeNull();
  });

  it("says nothing of varying on a question the reader cannot edit", async () => {
    renderPool([examQuestion("a", "draft", "number")], API, { state: "submitted" });
    await screen.findByLabelText("Title");
    expect(screen.queryByRole("button", { name: "Vary this question" })).toBeNull();
  });
});
