import { screen, waitFor, within } from "@testing-library/react";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import { type Event, entryOf } from "../learner/log";
import { learnerStore } from "../learner/shared";
import { EvidenceSync } from "../learner/useEvidence";
import { answering, renderAt, SIGNED_OUT } from "../test-kit.fixture";
import { KnowledgePage } from "./KnowledgePage";

const KNOWN: Event = { kind: "known", source: "checks" };
const told = async (...events: [string, Event][]) =>
  (await learnerStore()).add(
    events.map(([node, event], n) => ({
      ...entryOf(node, event, new Date(Date.UTC(2026, 0, 1, 0, 0, n))),
      owner: null,
      sent: false,
    })),
  );
const topic = (id: string, title: string, region: string) => ({
  id,
  title,
  claim: "",
  level: "foundations",
  minutes: 5,
  region: { id: region, name: region },
});
const page = (
  <>
    <EvidenceSync />
    <KnowledgePage />
  </>
);
const at = () => renderAt("/knowledge", <Route path="/knowledge" element={page} />);

afterEach(() => vi.unstubAllGlobals());

describe("What you know", () => {
  it("is every known topic by subject, with what the last self-test showed", async () => {
    await told(
      ["k-mers", KNOWN],
      ["dna", KNOWN],
      ["splicing", KNOWN],
      ["tpm", KNOWN],
      ["a-gone-one", KNOWN],
      ["tpm", { kind: "forgotten" }],
      ["dna", { kind: "tested", result: "shaky" }],
      ["dna", { kind: "tested", result: "solid" }],
      ["k-mers", { kind: "tested", result: "shaky" }],
    );
    answering({
      "GET /api/me": SIGNED_OUT,
      "GET /api/topics?node=a-gone-one&node=dna&node=k-mers&node=splicing": {
        body: [
          topic("dna", "DNA", "Biology"),
          topic("k-mers", "k-mers", "Sequences"),
          topic("splicing", "Splicing", "Biology"),
        ],
      },
    });
    at();
    const biology = await screen.findByRole("region", { name: "Biology" });
    expect(within(biology).getAllByRole("link")).toHaveLength(2);
    expect(within(biology).getByRole("link", { name: "DNA solid" })).toHaveAttribute(
      "href",
      "/node/dna",
    );
    expect(within(biology).getByRole("link", { name: "Splicing" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "k-mers shaky" })).toBeInTheDocument();
    expect(screen.getByText("3 topics")).toBeInTheDocument();
  });

  it("asks for a hundred at a time", async () => {
    await told(...Array.from({ length: 101 }, (_, n): [string, Event] => [`n${n}`, KNOWN]));
    const fake = answering({ "GET /api/me": SIGNED_OUT });
    at();
    const asked = () =>
      fake.mock.calls.map(([url]) => String(url)).filter((url) => url.startsWith("/api/topics"));
    await waitFor(() => expect(asked()).toHaveLength(2));
    expect(asked().map((url) => url.split("node=").length - 1)).toEqual([100, 1]);
  });

  it("says nothing is known yet, with a way to Start", async () => {
    answering({ "GET /api/me": SIGNED_OUT });
    at();
    expect(await screen.findByText(/Nothing yet/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /learn/ })).toHaveAttribute("href", "/start");
  });
});
