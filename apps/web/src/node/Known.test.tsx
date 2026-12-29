import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { entryOf } from "../learner/log";
import { learnerStore } from "../learner/shared";
import { useEvidence } from "../learner/useEvidence";
import { answering, SIGNED_OUT } from "../test-kit.fixture";
import { Known } from "./Known";

const NO_CHECKS = { id: "tpm", questions: [], problem: null };
const TWO_CHECKS = { id: "k-mers", questions: [{ id: "q1" }, { id: "q2" }], problem: null };

function Answer({ check }: { check: string }) {
  const { append } = useEvidence();
  return (
    <button
      type="button"
      onClick={() => append("k-mers", { kind: "answer", check, right: true, hints: 0 })}
    >
      {`answer ${check}`}
    </button>
  );
}

function draw(node: typeof NO_CHECKS | typeof TWO_CHECKS, extra: React.ReactNode = null) {
  answering({ "GET /api/me": SIGNED_OUT });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Known node={node} />
      {extra}
    </QueryClientProvider>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("the end of a node page (M8.2 D7)", () => {
  it("offers I've got this on a node with no checks, and marks it known on the learner's word", async () => {
    draw(NO_CHECKS);
    await userEvent.click(await screen.findByRole("button", { name: "I've got this" }));
    expect(screen.getByText("Known")).toBeInTheDocument();
    const [entry] = await (await learnerStore()).owned(null);
    expect(entry).toMatchObject({ node: "tpm", kind: "known", source: "own-word" });
  });

  it("shows nothing on a node whose checks are not passed yet", async () => {
    draw(TWO_CHECKS, <Answer check="q1" />);
    await userEvent.click(await screen.findByRole("button", { name: "answer q1" }));
    expect(screen.queryByText("Known")).toBeNull();
    expect(screen.queryByRole("button", { name: "I've got this" })).toBeNull();
  });

  it("marks the node known, once, when its last check is answered right", async () => {
    draw(TWO_CHECKS, [<Answer key="1" check="q1" />, <Answer key="2" check="q2" />]);
    await userEvent.click(await screen.findByRole("button", { name: "answer q1" }));
    await userEvent.click(screen.getByRole("button", { name: "answer q2" }));
    expect(await screen.findByText("Known")).toBeInTheDocument();
    const marks = (await (await learnerStore()).owned(null)).filter((e) => e.kind === "known");
    expect(marks).toHaveLength(1);
    expect(marks[0]).toMatchObject({ source: "checks" });
  });

  it("forgets on request: the checks must be passed again", async () => {
    const store = await learnerStore();
    await store.add(
      [
        entryOf("k-mers", { kind: "answer", check: "q1", right: true, hints: 0 }),
        entryOf("k-mers", { kind: "answer", check: "q2", right: true, hints: 0 }),
        entryOf("k-mers", { kind: "known", source: "checks" }),
      ].map((entry) => ({ ...entry, owner: null, sent: false })),
    );
    draw(TWO_CHECKS);
    await userEvent.click(await screen.findByRole("button", { name: "I've forgotten this" }));
    expect(screen.queryByText("Known")).toBeNull();
    expect(screen.queryByRole("button", { name: "I've got this" })).toBeNull();
  });
});
