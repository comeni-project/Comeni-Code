import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Field, Select, TextInput, useFieldId } from "./Field";

// A control of its own, as MarkdownField is: it takes the field's id rather than making one.
function Custom() {
  const { id, describedBy, invalid } = useFieldId();
  return <textarea id={id} aria-describedby={describedBy} aria-invalid={invalid} />;
}

describe("Field", () => {
  it("wires its label, hint and errors to its control", () => {
    render(
      <Field label="Title" hint="One line" errors={["Too long"]}>
        <TextInput value="" onChange={() => {}} />
      </Field>,
    );
    const input = screen.getByRole("textbox", { name: "Title" });
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input).toHaveAccessibleDescription("One line Too long");
  });

  it("gives a custom control its id", () => {
    render(
      <Field label="Body" errors={["Empty"]}>
        <Custom />
      </Field>,
    );
    const custom = screen.getByRole("textbox");
    expect(custom).toHaveAccessibleDescription("Empty");
    expect(custom).toHaveAttribute("aria-invalid", "true");
  });

  it("holds a native select with its option groups", () => {
    render(
      <Field label="State">
        <Select value="a" onChange={() => {}}>
          <optgroup label="Open">
            <option value="a">Asked</option>
          </optgroup>
        </Select>
      </Field>,
    );
    expect(screen.getByRole("combobox", { name: "State" })).toHaveValue("a");
  });
});
