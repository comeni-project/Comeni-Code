import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import type { QuestionOut } from "../api/schema";
import { TryQuestion } from "./TryQuestion";

const number: QuestionOut = {
  id: "q",
  kind: "number",
  ask: "How much?",
  options: null,
  answer: 0.8,
  unit: null,
  tolerance: 0.001,
  accept: [],
  exact: false,
  steps: null,
  hints: [],
  rationale: "Because.",
};

const typed = async (text: string, answer = 0.8) => {
  const onEvent = vi.fn();
  render(<TryQuestion question={{ ...number, answer }} number={1} big onEvent={onEvent} />);
  if (text !== "") await userEvent.type(screen.getByLabelText("Your answer"), text);
  await userEvent.click(screen.getByRole("button", { name: "Check" }));
  return onEvent;
};

it.each<[string, number]>([
  ["0,8", 0.8],
  ["1,000,000", 1000000],
])("a try question takes %s as it is typed", async (text, answer) => {
  const onEvent = await typed(text, answer);
  expect(onEvent).toHaveBeenCalledExactlyOnceWith(
    expect.objectContaining({ kind: "answer", right: true }),
  );
});

it.each(["", "lots"])("%j is not a wrong answer: it asks for a number", async (text) => {
  const onEvent = await typed(text);
  expect(onEvent).not.toHaveBeenCalled();
  expect(screen.getByRole("alert")).toHaveTextContent("Enter a number, such as 0.8");
});
