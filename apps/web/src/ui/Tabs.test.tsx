import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { TabPanel, Tabs } from "./Tabs";

const TABS = [
  { key: "a", label: "Alpha" },
  { key: "b", label: "Beta" },
  { key: "c", label: "Gamma" },
] as const;

describe("Tabs", () => {
  it("moves focus with the arrow keys and chooses with Enter", async () => {
    const onSelect = vi.fn();
    render(<Tabs id="t" label="Things" look="page" tabs={TABS} value="a" onSelect={onSelect} />);
    await userEvent.tab();
    expect(screen.getByRole("tab", { name: "Alpha" })).toHaveFocus();
    await userEvent.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Beta" })).toHaveFocus();
    expect(onSelect).not.toHaveBeenCalled(); // focus alone never chooses (a page may ask first)
    await userEvent.keyboard("{End}");
    expect(screen.getByRole("tab", { name: "Gamma" })).toHaveFocus();
    await userEvent.keyboard("{Enter}");
    expect(onSelect).toHaveBeenCalledWith("c");
  });

  it("points only the chosen tab at a panel, the one that is drawn", () => {
    render(
      <>
        <Tabs id="t" label="Things" look="page" tabs={TABS} value="b" onSelect={() => {}} />
        <TabPanel tabsId="t" tab="b">
          The second
        </TabPanel>
      </>,
    );
    const controls = screen.getAllByRole("tab").map((tab) => tab.getAttribute("aria-controls"));
    expect(controls).toEqual([null, "t-panel-b", null]);
    expect(document.getElementById("t-panel-b")).not.toBeNull();
  });

  it("is one tab stop, the chosen tab", () => {
    render(<Tabs id="t" label="Things" look="panel" tabs={TABS} value="b" onSelect={() => {}} />);
    const tabIndex = screen.getAllByRole("tab").map((tab) => tab.getAttribute("tabindex"));
    expect(tabIndex).toEqual(["-1", "0", "-1"]);
  });

  it("names each panel by its tab", () => {
    render(
      <>
        <Tabs id="t" label="Things" look="pill" tabs={TABS} value="a" onSelect={() => {}} />
        <TabPanel tabsId="t" tab="a">
          The first
        </TabPanel>
      </>,
    );
    expect(screen.getByRole("tab", { name: "Alpha" })).toHaveAttribute(
      "aria-controls",
      "t-panel-a",
    );
    expect(screen.getByRole("tabpanel", { name: "Alpha" })).toHaveTextContent("The first");
  });
});
