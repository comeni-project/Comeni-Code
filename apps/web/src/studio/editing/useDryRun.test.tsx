// The dry run (part 8 spec, K5): asked once typing pauses for half a second, one request in
// flight, an answer for an older copy dropped.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { queryKeys } from "../../api/queries";
import type { DraftOut } from "../../api/schema";
import { setFigure } from "../editing/edits";
import { PAUSE, useDryRun } from "../editing/useDryRun";

const checked = (saves: boolean) => ({ saves, problems: [], warnings: [], figure: null });

function harness() {
  const client = new QueryClient();
  client.setQueryData(queryKeys.draft("d-1"), { public_id: "d-1", revision: 3 } as DraftOut);
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  );
  const answers: ((value: Response) => void)[] = [];
  const fake = vi.fn(
    (_url: string, _init?: RequestInit) =>
      new Promise<Response>((resolve) => {
        answers.push(resolve);
      }),
  );
  vi.stubGlobal("fetch", fake);
  const hook = renderHook(
    ({ text }: { text: string }) => useDryRun("d-1", setFigure("flow", text) as { edit: never }),
    { wrapper, initialProps: { text: "a" } },
  );
  const answer = async (n: number, saves: boolean) => {
    await act(async () => {
      answers[n]?.(new Response(JSON.stringify(checked(saves)), { status: 200 }));
    });
  };
  const sent = (n: number) => JSON.parse(String(fake.mock.calls[n]?.[1]?.body));
  return { fake, hook, answer, sent };
}

beforeEach(() => vi.useFakeTimers());
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("useDryRun", () => {
  it("asks once typing pauses, with the edit Save would send", async () => {
    const { fake, hook, sent } = harness();
    hook.rerender({ text: "ab" });
    hook.rerender({ text: "abc" });
    await act(async () => vi.advanceTimersByTime(PAUSE - 1));
    expect(fake).not.toHaveBeenCalled();
    await act(async () => vi.advanceTimersByTime(1));
    expect(fake).toHaveBeenCalledOnce();
    expect(sent(0)).toMatchObject({
      revision: 3,
      dry_run: true,
      edit: { kind: "set-figure", stem: "flow", text: "abc" },
    });
  });

  it("sends one at a time: a newer copy waits for the answer, then goes alone", async () => {
    const { fake, hook, answer, sent } = harness();
    await act(async () => vi.advanceTimersByTime(PAUSE));
    hook.rerender({ text: "b" });
    await act(async () => vi.advanceTimersByTime(PAUSE));
    hook.rerender({ text: "c" });
    await act(async () => vi.advanceTimersByTime(PAUSE));
    expect(fake).toHaveBeenCalledOnce();
    await answer(0, false);
    expect(fake).toHaveBeenCalledTimes(2);
    expect(sent(1).edit.text).toBe("c");
  });

  it("drops an answer for a copy no longer on screen", async () => {
    const { hook, answer } = harness();
    await act(async () => vi.advanceTimersByTime(PAUSE));
    hook.rerender({ text: "b" });
    await answer(0, true);
    expect(hook.result.current.checked).toBeNull();
    expect(hook.result.current.pending).toBe(true);
    await act(async () => vi.advanceTimersByTime(PAUSE));
    await answer(1, true);
    expect(hook.result.current.checked?.saves).toBe(true);
  });
});

describe("useDryRun after a refusal (the final review)", () => {
  it("clears a refusal once the copy changes, and asks again when the draft moves on", async () => {
    const client = new QueryClient();
    client.setQueryData(queryKeys.draft("d-1"), { public_id: "d-1", revision: 3 } as DraftOut);
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    );
    const fake = vi.fn(async (_url: string, init?: RequestInit) => {
      const revision = JSON.parse(String(init?.body)).revision;
      return revision === 3
        ? new Response(JSON.stringify({ detail: "Stale.", code: "CA0203" }), { status: 409 })
        : new Response(JSON.stringify(checked(true)), { status: 200 });
    });
    vi.stubGlobal("fetch", fake);
    const hook = renderHook(
      ({ text }: { text: string }) => useDryRun("d-1", setFigure("flow", text) as { edit: never }),
      { wrapper, initialProps: { text: "a" } },
    );
    await act(async () => vi.advanceTimersByTime(PAUSE));
    expect(hook.result.current.error).not.toBeNull();
    hook.rerender({ text: "b" });
    expect(hook.result.current.error).toBeNull();
    expect(hook.result.current.pending).toBe(true);
    // Reload: the draft moves on to revision 4, and the copy is asked again with no typing.
    await act(async () => {
      client.setQueryData(queryKeys.draft("d-1"), { public_id: "d-1", revision: 4 } as DraftOut);
    });
    await act(async () => vi.advanceTimersByTime(PAUSE));
    expect(hook.result.current.checked?.saves).toBe(true);
  });
});
