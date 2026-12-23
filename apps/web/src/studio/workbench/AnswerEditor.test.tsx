import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import type { Answer } from "../../body/grading";
import { OPTIONS, TRACE_PATH } from "../../figures/answer/answers.fixture";
import { AnswerEditor, blankAnswer } from "./AnswerEditor";

function Harness({ start, exam = false, seen }: { start: Answer; exam?: boolean; seen: Answer[] }) {
  const [value, setValue] = useState(start);
  return (
    <AnswerEditor
      value={value}
      exam={exam}
      onChange={(next) => {
        seen.push(next);
        setValue(next);
      }}
    />
  );
}

const CHOICE: Answer = {
  kind: "choice",
  options: [
    { text: "A", right: true, misconception: "" },
    { text: "B", right: false, misconception: "" },
  ],
};

describe("AnswerEditor", () => {
  it("offers the four kinds", () => {
    render(<Harness start={CHOICE} seen={[]} />);
    for (const name of ["Choice", "Number", "Sequence", "Order"]) {
      expect(screen.getByRole("radio", { name })).toBeInTheDocument();
    }
  });

  it("a new kind starts anew, keeping nothing of the last (CS0337)", () => {
    expect(blankAnswer("order", false)).toEqual({ kind: "order", steps: ["", "", ""] });
    expect(blankAnswer("sequence", false)).toEqual({ kind: "sequence", value: "" });
    expect(blankAnswer("choice", true)).toMatchObject({ kind: "choice" });
  });

  it("switches kind from its radio", () => {
    const seen: Answer[] = [];
    render(<Harness start={CHOICE} seen={seen} />);
    fireEvent.click(screen.getByRole("radio", { name: "Order" }));
    expect(seen.at(-1)).toEqual({ kind: "order", steps: ["", "", ""] });
  });

  it("edits a sequence's answer, accepted answers and exact", () => {
    const seen: Answer[] = [];
    render(<Harness start={blankAnswer("sequence", false)} seen={seen} />);
    fireEvent.change(screen.getByLabelText("Answer"), { target: { value: "ACGTT" } });
    fireEvent.change(screen.getByLabelText("Also accepted"), {
      target: { value: "acgtt\nAC GTT" },
    });
    fireEvent.click(screen.getByLabelText("Exact: letter for letter"));
    expect(seen.at(-1)).toMatchObject({
      value: "ACGTT",
      accept: ["acgtt", "AC GTT"],
      exact: true,
    });
  });

  it("edits an order's steps, in their right order", () => {
    const seen: Answer[] = [];
    render(<Harness start={blankAnswer("order", false)} seen={seen} />);
    fireEvent.change(screen.getByLabelText("Step 1"), {
      target: { value: "Cut reads into k-mers" },
    });
    fireEvent.click(screen.getByRole("button", { name: "+ Step" }));
    expect(seen.at(-1)).toMatchObject({ steps: ["Cut reads into k-mers", "", "", ""] });
    expect(screen.getByRole("button", { name: "Remove step 1" })).toBeEnabled();
  });

  it("keeps at least three steps", () => {
    render(<Harness start={blankAnswer("order", false)} seen={[]} />);
    expect(screen.getByRole("button", { name: "Remove step 1" })).toBeDisabled();
  });

  it("in the exam pool, a wrong option names a misconception or is plain", () => {
    const seen: Answer[] = [];
    render(<Harness start={CHOICE} exam seen={seen} />);
    fireEvent.change(screen.getByLabelText("Misconception of option B"), {
      target: { value: "reads a repeat as an error" },
    });
    expect((seen.at(-1) as Extract<Answer, { kind: "choice" }>).options[1]).toMatchObject({
      misconception: "reads a repeat as an error",
      plain: false,
    });
    fireEvent.click(screen.getByLabelText("Option B is plain on purpose"));
    expect((seen.at(-1) as Extract<Answer, { kind: "choice" }>).options[1]).toMatchObject({
      misconception: "",
      plain: true,
    });
    expect(screen.queryByLabelText("Misconception of option A")).toBeNull();
    expect(screen.getByText("Options are shuffled per learner.")).toBeInTheDocument();
  });

  it("marking an option right clears its misconception and plain", () => {
    const seen: Answer[] = [];
    const start = {
      ...CHOICE,
      options: [
        { text: "A", right: true, misconception: "", plain: false },
        { text: "B", right: false, misconception: "", plain: true },
      ],
    };
    render(<Harness start={start} exam seen={seen} />);
    fireEvent.click(screen.getByLabelText("Option B is the right answer"));
    expect((seen.at(-1) as Extract<Answer, { kind: "choice" }>).options[1]).toMatchObject({
      right: true,
      misconception: "",
      plain: false,
    });
  });

  it("marks the right option and names each wrong one's misconception, as the board does", () => {
    render(<Harness start={CHOICE} exam seen={[]} />);
    expect(screen.getByText("Correct answer")).toBeInTheDocument();
    expect(screen.getByText("Misconception:")).toBeInTheDocument();
  });

  it("a try question's options have no misconception (#257)", () => {
    render(<Harness start={CHOICE} seen={[]} />);
    expect(screen.queryByLabelText(/Misconception of option/)).toBeNull();
    expect(screen.queryByText("Options are shuffled per learner.")).toBeNull();
  });
});

describe("figure answers and figure options (M6.6b spec, M6FA.7)", () => {
  const FIGURES = {
    tasked: [TRACE_PATH],
    plain: OPTIONS.map((o) => o.stem),
    chosen: null,
    onChoose: () => {},
  };

  it("offers Figure as a fifth kind, clearing the other kinds' fields", () => {
    render(<Harness start={CHOICE} seen={[]} />);
    expect(screen.getByRole("radio", { name: "Figure" })).toBeInTheDocument();
    expect(blankAnswer("figure", false)).toEqual({ kind: "figure", figure: "" });
  });

  it("answers by a figure with a task, its computed answer named", () => {
    const chosen: string[] = [];
    render(
      <AnswerEditor
        value={{ kind: "figure", figure: "trace-path" }}
        onChange={() => {}}
        figures={{ ...FIGURES, chosen: "trace-path", onChoose: (s) => chosen.push(s) }}
      />,
    );
    const select = screen.getByRole("combobox", { name: "Answered by" });
    expect([...select.querySelectorAll("option")].map((o) => o.value)).toEqual(["", "trace-path"]);
    expect(screen.getByTestId("figure-answer-computed")).toHaveTextContent(
      "right: ACG → CGT → GTT → TTA → TAG",
    );
    fireEvent.change(select, { target: { value: "" } });
    expect(chosen).toEqual([""]);
  });

  it("makes an option a figure, saved as its stem", () => {
    const seen: Answer[] = [];
    render(<AnswerEditor value={CHOICE} onChange={(next) => seen.push(next)} figures={FIGURES} />);
    const select = screen.getByRole("combobox", { name: "Option A is" });
    expect([...select.querySelectorAll("option")].map((o) => o.value)).toEqual([
      "",
      ...OPTIONS.map((o) => o.stem),
    ]);
    fireEvent.change(select, { target: { value: "options-tip" } });
    expect((seen.at(-1) as Extract<Answer, { kind: "choice" }>).options[0]).toEqual({
      text: "",
      right: true,
      misconception: "",
      figure: "options-tip",
    });
  });
});
