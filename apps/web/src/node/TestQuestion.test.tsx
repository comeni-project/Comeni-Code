import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ERROR_BUBBLE, OPTIONS } from "../figures/answer/answers.fixture";
import { type TestAsk, TestQuestion } from "./TestQuestion";

const STEM: TestAsk["stem"] = [
  { kind: "text", markdown: "Which mark does a mid-read error leave?\n" },
];
const option = (text: string, figure: string | null = null) => ({ text, right: false, figure });
const choice: TestAsk = {
  stem: STEM,
  answer: { kind: "choice", options: ["A bubble", "A tip", "A clean path"].map((t) => option(t)) },
};
const asking = (answer: TestAsk["answer"], stem = STEM): TestAsk => ({ stem, answer });

describe("TestQuestion", () => {
  it("asks as a test does: its place, no hints, no feedback (M4P.7)", () => {
    render(<TestQuestion ask={choice} number={2} of={6} />);
    expect(screen.getByText("Question 2 of 6 · no hints in a test")).toBeInTheDocument();
    expect(screen.getByText("Which mark does a mid-read error leave?")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "B A tip" }));
    expect(screen.getByRole("button", { name: "B A tip" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.queryByRole("button", { name: /hint/i })).toBeNull();
    expect(screen.queryByText(/Not quite|Right/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Check" })).toBeNull();
  });

  it("takes a number with its unit, and a sequence as text", () => {
    const number = asking({ kind: "number", value: 0, unit: "reads" });
    const { rerender } = render(<TestQuestion ask={number} number={1} of={1} />);
    expect(screen.getByLabelText("Your answer")).toBeInTheDocument();
    expect(screen.getByText("reads")).toBeInTheDocument();
    rerender(<TestQuestion ask={asking({ kind: "sequence", value: "" })} number={1} of={1} />);
    expect(screen.getByLabelText("Your answer")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Check" })).toBeNull();
  });

  it("deals an order's steps without a Check button", () => {
    const order = asking({ kind: "order", steps: ["a", "b", "c"] });
    render(
      <TestQuestion ask={order} number={1} of={1} shuffle={(steps) => [...steps].reverse()} />,
    );
    expect(screen.getAllByRole("listitem").map((li) => li.textContent?.charAt(0))).toEqual([
      "c",
      "b",
      "a",
    ]);
    expect(screen.queryByRole("button", { name: "Check" })).toBeNull();
  });

  it("draws a sequence block in its stem", () => {
    const stem = [...choice.stem, { kind: "sequence" as const, letters: "ACGT\n" }];
    render(<TestQuestion ask={{ ...choice, stem }} number={1} of={1} />);
    expect(screen.getByText(/ACGT/)).toBeInTheDocument();
  });

  it("gives a choice's index when answered (M4RS.4)", async () => {
    const onAnswer = vi.fn();
    render(<TestQuestion ask={choice} number={1} of={1} onAnswer={onAnswer} />);
    const answer = screen.getByRole("button", { name: "Answer" });
    expect(answer).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "B A tip" }));
    await userEvent.click(answer);
    expect(onAnswer).toHaveBeenCalledWith(1);
  });

  it("gives a number as a number, and keeps Answer off for what is not one", async () => {
    const onAnswer = vi.fn();
    render(
      <TestQuestion
        ask={asking({ kind: "number", value: 0, unit: "TPM" }, [])}
        number={1}
        of={1}
        onAnswer={onAnswer}
      />,
    );
    const field = screen.getByLabelText("Your answer");
    await userEvent.type(field, "seven");
    expect(screen.getByRole("button", { name: "Answer" })).toBeDisabled();
    await userEvent.clear(field);
    await userEvent.type(field, "7.5e5");
    await userEvent.click(screen.getByRole("button", { name: "Answer" }));
    expect(onAnswer).toHaveBeenCalledWith(750000);
  });

  it("draws no Answer without onAnswer", () => {
    render(<TestQuestion ask={choice} number={1} of={1} />);
    expect(screen.queryByRole("button", { name: "Answer" })).toBeNull();
  });
});

describe("a test question answered by the figure (M6.6b spec, M6FA.4)", () => {
  it("draws the stem's figure as the answer and sends the k-mers picked", () => {
    const onAnswer = vi.fn();
    const ask = asking({ kind: "figure", figure: "error-bubble" }, [
      { kind: "text", markdown: "Click a k-mer only the wrong read holds.\n" },
      { kind: "figure", file: "error-bubble", caption: "The reads' graph.\n" },
    ]);
    const { container } = render(
      <TestQuestion ask={ask} number={7} of={12} figures={[ERROR_BUBBLE]} onAnswer={onAnswer} />,
    );
    expect(container.querySelectorAll("svg[role=img]")).toHaveLength(1);
    expect(container.querySelector("[data-artifact]")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /^TCA$/ }));
    fireEvent.click(screen.getByRole("button", { name: "Answer" }));
    expect(onAnswer).toHaveBeenCalledWith(["TCA"]);
  });

  it("offers figures as options, sent by their place", () => {
    const onAnswer = vi.fn();
    const ask = asking({ kind: "choice", options: OPTIONS.map((o) => option("", o.stem)) });
    render(<TestQuestion ask={ask} number={8} of={12} figures={OPTIONS} onAnswer={onAnswer} />);
    fireEvent.click(screen.getByRole("button", { name: "B options-bubble: a graph of k-mers." }));
    fireEvent.click(screen.getByRole("button", { name: "Answer" }));
    expect(onAnswer).toHaveBeenCalledWith(1);
  });

  it("plain: the question and its answers alone, and tells the page what is given (M8.3 P6)", () => {
    const onGiven = vi.fn();
    const { rerender } = render(<TestQuestion plain ask={choice} onGiven={onGiven} />);
    expect(screen.queryByText(/Question|hints|key/)).toBeNull();
    expect(screen.queryByRole("button", { name: "Answer" })).toBeNull();
    expect(onGiven).toHaveBeenLastCalledWith(null);
    fireEvent.click(screen.getByRole("button", { name: "A tip" }));
    expect(onGiven).toHaveBeenLastCalledWith(1);

    const order = asking({ kind: "order", steps: ["one", "two"] });
    rerender(
      <TestQuestion
        key="order"
        plain
        ask={order}
        onGiven={onGiven}
        shuffle={(steps) => [...steps].reverse()}
      />,
    );
    expect(onGiven).toHaveBeenLastCalledWith(null); // as dealt: never right, so not an answer
    fireEvent.click(screen.getByRole("button", { name: "Move one up" }));
    expect(onGiven).toHaveBeenLastCalledWith(["one", "two"]);
  });
});
