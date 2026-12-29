// One shortcut scope (part 6, D4): a key acts only while focus is inside its region, never while
// typing, never with a modifier (WCAG 2.1.4).
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ShortcutScope, useShortcut } from "./shortcuts";

function Inner({ run }: { run: () => void }) {
  useShortcut("a", run);
  return <button type="button">inner</button>;
}

function Page({ j, a }: { j: () => void; a: () => void }) {
  return (
    <>
      <button type="button">outside</button>
      <ShortcutScope label="The queue" keys={{ j }}>
        <button type="button">in the list</button>
        <input aria-label="a note" />
        <Inner run={a} />
      </ShortcutScope>
    </>
  );
}

describe("ShortcutScope", () => {
  it("runs a key pressed inside it, its own and a child's", () => {
    const j = vi.fn();
    const a = vi.fn();
    render(<Page j={j} a={a} />);
    fireEvent.keyDown(screen.getByRole("button", { name: "in the list" }), { key: "j" });
    fireEvent.keyDown(screen.getByRole("button", { name: "inner" }), { key: "a" });
    expect(j).toHaveBeenCalledOnce();
    expect(a).toHaveBeenCalledOnce();
  });

  it("never runs a key pressed outside it, while typing, or with a modifier", () => {
    const j = vi.fn();
    const a = vi.fn();
    render(<Page j={j} a={a} />);
    fireEvent.keyDown(screen.getByRole("button", { name: "outside" }), { key: "j" });
    fireEvent.keyDown(document.body, { key: "a" });
    fireEvent.keyDown(screen.getByLabelText("a note"), { key: "j" });
    fireEvent.keyDown(screen.getByRole("button", { name: "in the list" }), {
      key: "j",
      ctrlKey: true,
    });
    expect(j).not.toHaveBeenCalled();
    expect(a).not.toHaveBeenCalled();
  });

  it("is a named group a keyboard can reach", () => {
    render(<Page j={vi.fn()} a={vi.fn()} />);
    expect(screen.getByRole("group", { name: "The queue" })).toHaveAttribute("tabindex", "-1");
  });
});

function Two({ both, first, later }: { both: boolean; first: () => void; later: () => void }) {
  return (
    <ShortcutScope label="Both">
      <button type="button">here</button>
      <Inner run={first} />
      {both && <Inner run={later} />}
    </ShortcutScope>
  );
}

describe("the review's cases (part 6)", () => {
  it("keeps a key two parts share when the later goes", () => {
    const first = vi.fn();
    const later = vi.fn();
    const { rerender } = render(<Two both first={first} later={later} />);
    rerender(<Two both={false} first={first} later={later} />);
    fireEvent.keyDown(screen.getByRole("button", { name: "here" }), { key: "a" });
    expect(first).toHaveBeenCalledOnce();
    expect(later).not.toHaveBeenCalled();
  });

  it("runs a key from a tick box, and not from text editable or a field", () => {
    const j = vi.fn();
    render(
      <ShortcutScope label="List" keys={{ j }}>
        <input type="checkbox" aria-label="tick" />
        <div contentEditable="false" data-testid="fixed">
          fixed
        </div>
        <div contentEditable data-testid="editable">
          <span>editable</span>
        </div>
      </ShortcutScope>,
    );
    fireEvent.keyDown(screen.getByLabelText("tick"), { key: "j" });
    fireEvent.keyDown(screen.getByTestId("fixed"), { key: "j" });
    fireEvent.keyDown(screen.getByText("editable"), { key: "j" });
    expect(j).toHaveBeenCalledTimes(2);
  });
});
