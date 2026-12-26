import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Segmented } from "./Segmented";

describe("Segmented", () => {
  it("is one tab stop, and the arrow keys choose", async () => {
    const onChange = vi.fn();
    render(
      <Segmented
        label="View"
        options={[
          { key: "map", label: "Map" },
          { key: "list", label: "List" },
        ]}
        value="map"
        onChange={onChange}
      />,
    );
    await userEvent.tab();
    expect(screen.getByRole("radio", { name: "Map" })).toHaveFocus();
    await userEvent.keyboard("{ArrowRight}");
    expect(onChange).toHaveBeenCalledWith("list");
  });

  it("skips a disabled option", async () => {
    const onChange = vi.fn();
    render(
      <Segmented
        label="Kind"
        options={[
          { key: "a", label: "A" },
          { key: "b", label: "B" },
          { key: "c", label: "C" },
        ]}
        value="a"
        onChange={onChange}
        disabled={(key) => key === "b"}
      />,
    );
    expect(screen.getByRole("radio", { name: "B" })).toBeDisabled();
    await userEvent.click(screen.getByRole("radio", { name: "B" }));
    expect(onChange).not.toHaveBeenCalled();
  });

  it("skips a disabled option with the arrow keys", async () => {
    const onChange = vi.fn();
    render(
      <Segmented
        label="Kind"
        options={[
          { key: "a", label: "A" },
          { key: "b", label: "B" },
          { key: "c", label: "C" },
        ]}
        value="a"
        onChange={onChange}
        disabled={(key) => key === "b"}
      />,
    );
    await userEvent.tab();
    await userEvent.keyboard("{ArrowRight}");
    expect(onChange).toHaveBeenCalledWith("c");
    expect(onChange).not.toHaveBeenCalledWith("b");
  });

  it("takes boolean and number keys, and a label of whether it is chosen", async () => {
    const onChange = vi.fn();
    const { rerender } = render(
      <Segmented
        label="Show"
        options={[
          { key: false, label: "Off" },
          { key: true, label: "On" },
        ]}
        value={false}
        onChange={onChange}
      />,
    );
    await userEvent.click(screen.getByRole("radio", { name: "On" }));
    expect(onChange).toHaveBeenCalledWith(true);
    rerender(
      <Segmented
        label="Questions"
        options={[5, 12].map((count) => ({
          key: count,
          label: (chosen: boolean) => (chosen ? `all ${count}` : String(count)),
          name: `${count} questions`,
        }))}
        value={12}
        onChange={onChange}
      />,
    );
    expect(screen.getByText("all 12")).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "5 questions" })).not.toBeChecked();
  });
});
