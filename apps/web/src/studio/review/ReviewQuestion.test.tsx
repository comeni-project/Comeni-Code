// A figure question in review (M6.6b spec, M6FA.7; M4R.4): asked by its figure, the selection
// sent as the answer, the right path shown once answered.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ReviewQuestionOut, TryQuestion } from "../../api/schema";
import { OPTIONS, PATH, TRACE_PATH } from "../../figures/answer/answers.fixture";
import { answering, renderAt } from "../../test-kit.fixture";
import { ReviewQuestion, shownGiven, theKey } from "./ReviewQuestion";

afterEach(() => vi.unstubAllGlobals());

const ASKED = {
  id: "trace-the-path",
  ask: "Trace the path that spells ACGTTAG.",
  figure: "trace-path",
  hints: ["Five k-mers."],
  rationale: "",
};
// As review sends it before an answer: the question whole, its key hidden (K3).
const TRACE: ReviewQuestionOut = {
  id: "trace-the-path",
  pool: "try",
  shown: false,
  given: null,
  right: null,
  question: { ...ASKED, answer: { kind: "figure", figure: "trace-path", accept: [] } },
};
const keyed = (answer: TryQuestion["answer"], rationale = ""): ReviewQuestionOut => ({
  ...TRACE,
  shown: true,
  question: { ...ASKED, answer, rationale },
});

const show = (question: ReviewQuestionOut, figures = [TRACE_PATH]) =>
  renderAt(
    "/",
    <Route
      path="/"
      element={<ReviewQuestion draftId="d-1" revision={4} question={question} figures={figures} />}
    />,
  );

describe("ReviewQuestion — a figure question", () => {
  it("is answered by tracing its figure, drawn once, and sends the k-mers picked", async () => {
    const fake = answering({
      "PUT /api/studio/drafts/d-1/review/answers/trace-the-path": {
        body: {
          ...keyed({ kind: "figure", figure: "trace-path", accept: [PATH] }, "Five."),
          given: PATH,
          right: true,
        },
      },
    });
    const { container } = show(TRACE);
    expect(container.querySelectorAll("svg[role=img]")).toHaveLength(1);
    for (const name of PATH)
      fireEvent.click(screen.getByRole("button", { name: new RegExp(`^${name}$`) }));
    fireEvent.click(screen.getByRole("button", { name: "Answer" }));
    await vi.waitFor(() => expect(fake).toHaveBeenCalled());
    const [, init] = fake.mock.calls.find(([url]) => String(url).includes("answers")) ?? [];
    expect(JSON.parse(String(init?.body))).toEqual({ given: PATH });
  });

  it("states the key as the path, and a figure option by its figure", () => {
    expect(theKey(keyed({ kind: "figure", figure: "trace-path", accept: [PATH] }))).toBe(
      PATH.join(" → "),
    );
    const pick = keyed({ kind: "figure", figure: "error-bubble", accept: [["GTC"], ["TCA"]] });
    expect(theKey(pick)).toBe("GTC or TCA");
    const options = keyed({
      kind: "choice",
      options: OPTIONS.map((o, at) => ({ text: "", right: at === 1, figure: o.stem })),
    });
    expect(theKey(options)).toBe("B · the figure options-bubble");
  });
});

describe("ReviewQuestion — a question that varies (M8.6 V6)", () => {
  const QUESTION = {
    id: "count",
    title: "",
    claim: "",
    stem: [{ kind: "text" as const, markdown: "How many 3-mers in 8 bases?\n" }],
    level: "foundations" as const,
    rationale: "",
  };
  const COUNT: ReviewQuestionOut = {
    ...TRACE,
    id: "count",
    pool: "exam",
    question: { ...QUESTION, answer: { kind: "number", value: 0 } },
    variants: {
      kind: "varied",
      kit: "kmer-count",
      params: { length: [8, 20], k: 3 },
      answers: "number",
    },
  };

  it("is answered at its first drawing, and shows no other until then", () => {
    answering({});
    show(COUNT, []);
    expect(screen.getByText("How many 3-mers in 8 bases?")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show another" })).toBeNull();
  });

  it("once answered, says what it is drawn by and draws others", async () => {
    const asked = { id: "count", title: "", claim: "" };
    const fake = answering({
      "GET /api/studio/drafts/d-1/exam/count/drawn?seed=1": {
        body: {
          questions: [
            {
              ...asked,
              stem: [{ kind: "text", markdown: "How many 3-mers in 12 bases?\n" }],
              answer: { kind: "number", value: 10 },
              level: "foundations",
              rationale: "",
            },
          ],
          level: "foundations",
          figures: [],
          images: [],
        },
      },
    });
    show(
      {
        ...COUNT,
        shown: true,
        given: 6,
        right: true,
        question: {
          ...QUESTION,
          answer: { kind: "number", value: 6 },
          rationale: "8 − 3 + 1 = 6.",
        },
      },
      [],
    );
    expect(screen.getByText("kmer-count · length 8–20 · k 3")).toBeInTheDocument();
    expect(await screen.findByText("How many 3-mers in 12 bases?")).toBeInTheDocument();
    expect(screen.getByText("Answer: 10")).toBeInTheDocument();
    expect(fake).toHaveBeenCalled();
  });

  it("draws afresh for a draft submitted again (#529)", async () => {
    const pool = (said: string) => ({
      body: {
        questions: [
          {
            id: "count",
            title: "",
            claim: "",
            stem: [{ kind: "text", markdown: `${said}\n` }],
            answer: { kind: "number", value: 1 },
            level: "foundations",
            rationale: "",
          },
        ],
        level: "foundations",
        figures: [],
        images: [],
      },
    });
    const answered = {
      ...COUNT,
      shown: true,
      given: 6,
      right: true,
      question: { ...QUESTION, answer: { kind: "number" as const, value: 6 } },
    };
    const drawn = "GET /api/studio/drafts/d-1/exam/count/drawn?seed=1";
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const at = (revision: number) => (
      <QueryClientProvider client={client}>
        <ReviewQuestion draftId="d-1" revision={revision} question={answered} />
      </QueryClientProvider>
    );
    answering({ [drawn]: pool("As first sent?") });
    const { rerender } = render(at(2));
    await screen.findByText("As first sent?");
    answering({ [drawn]: pool("As sent again?") });
    rerender(at(3));
    expect(await screen.findByText("As sent again?")).toBeInTheDocument();
  });
});

describe("ReviewQuestion — its words (part 2's review)", () => {
  it("says a number given as it was typed, its unit with the key", () => {
    const tpm = keyed({ kind: "number", value: 750000, unit: "TPM", tolerance: 1 });
    expect(shownGiven({ ...tpm, given: 750000 })).toBe("750000");
    expect(theKey(tpm)).toBe("750000 TPM (± 1)");
  });
});
