// Where focus goes when the page changes (part 6, D2; its review's cases).
import { act, render, screen, waitFor } from "@testing-library/react";
import { useEffect, useRef, useState } from "react";
import { Link, MemoryRouter, Navigate, Route, Routes } from "react-router";
import { describe, expect, it } from "vitest";
import { FocusOnNavigate, usePageTitle } from "./title";

function Page({ name }: { name: string }) {
  usePageTitle(name);
  return (
    <main>
      <h1>{name}</h1>
      <Link to="/b">to b</Link>
      <Link to="/a?x=1">same page</Link>
      <Link to="/late">late</Link>
      <Link to="/own">own</Link>
    </main>
  );
}

/** A page whose heading comes with its data. */
function Late() {
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const later = setTimeout(() => setReady(true), 200);
    return () => clearTimeout(later);
  }, []);
  return <main>{ready ? <h1>Late</h1> : <p>Loading…</p>}</main>;
}

/** A page that puts focus where its work is, as a question does. */
function Own() {
  const here = useRef<HTMLInputElement>(null);
  useEffect(() => here.current?.focus(), []);
  return (
    <main>
      <h1>Own</h1>
      <input ref={here} aria-label="answer" />
    </main>
  );
}

function app(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <FocusOnNavigate />
      <nav>
        <Link to="/b">rail to b</Link>
      </nav>
      <Routes>
        <Route path="/a" element={<Page name="A" />} />
        <Route path="/b" element={<Page name="B" />} />
        <Route path="/late" element={<Late />} />
        <Route path="/own" element={<Own />} />
        <Route path="/old" element={<Navigate replace to="/a" />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("FocusOnNavigate", () => {
  it("leaves focus be on the first load, and on a redirect that is part of it", async () => {
    app("/old");
    await screen.findByRole("heading", { name: "A" });
    await new Promise((settle) => setTimeout(settle, 50));
    expect(document.activeElement).toBe(document.body);
  });

  it("moves focus to the new page's heading, and not for a change of query alone", async () => {
    app("/a");
    act(() => screen.getByRole("link", { name: "same page" }).click());
    await new Promise((settle) => setTimeout(settle, 50));
    expect(document.activeElement).toBe(document.body);
    act(() => screen.getByRole("link", { name: "to b" }).click());
    await waitFor(() => expect(screen.getByRole("heading", { name: "B" })).toHaveFocus());
  });

  it("moves focus from a link that stays, as Studio's rail does", async () => {
    app("/a");
    const rail = screen.getByRole("link", { name: "rail to b" });
    rail.focus();
    act(() => rail.click());
    await waitFor(() => expect(screen.getByRole("heading", { name: "B" })).toHaveFocus());
  });

  it("waits for a heading that comes with its data", async () => {
    app("/a");
    act(() => screen.getByRole("link", { name: "late" }).click());
    await waitFor(() => expect(screen.getByRole("heading", { name: "Late" })).toHaveFocus(), {
      timeout: 1500,
    });
  });

  it("leaves focus where the page put it", async () => {
    app("/a");
    act(() => screen.getByRole("link", { name: "own" }).click());
    await new Promise((settle) => setTimeout(settle, 100));
    expect(screen.getByLabelText("answer")).toHaveFocus();
  });
});

function Shell({ inner }: { inner: boolean }) {
  usePageTitle("Drafts · Studio");
  return inner ? <Draft /> : null;
}
function Draft() {
  usePageTitle("k-mers · Drafts · Studio", 1);
  return null;
}

describe("usePageTitle (the review: a page inside a shell names itself)", () => {
  it("is the deepest name, and the shell's again once the page goes", () => {
    const { rerender } = render(<Shell inner />);
    expect(document.title).toBe("k-mers · Drafts · Studio · Comeni Code");
    rerender(<Shell inner={false} />);
    expect(document.title).toBe("Drafts · Studio · Comeni Code");
  });
});
