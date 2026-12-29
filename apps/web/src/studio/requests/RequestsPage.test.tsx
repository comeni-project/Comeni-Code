import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route } from "react-router";
import { expect, it } from "vitest";
import { answering, renderAt } from "../../test-kit.fixture";
import { RequestsPage } from "./RequestsPage";

it("shows request details and sends an explicit version-bound decision", async () => {
  const row = {
    public_id: "r-1",
    title: "DNA",
    description: "Explain base pairing.",
    state: "requested",
    version: 4,
    asked: 2,
    created_at: "2026-11-16T10:00:00Z",
    updated_at: "2026-11-16T10:00:00Z",
    snoozed_until: null,
    merged_node_id: "",
    decisions: [],
  };
  const fake = answering({
    "GET /api/studio/requests?state=requested&q=&offset=0": { body: [row] },
    "GET /api/studio/index/nodes": { body: [] },
    "POST /api/studio/requests/decisions": { body: [{ ...row, state: "accepted", version: 5 }] },
  });
  renderAt("/studio/requests", <Route path="/studio/requests" element={<RequestsPage />} />);
  await userEvent.click(await screen.findByRole("button", { name: "DNA" }));
  expect(screen.getByText("Explain base pairing.")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Decline" })).toBeDisabled();
  await userEvent.click(screen.getByRole("button", { name: "Accept" }));
  const call = fake.mock.calls.find(([, init]) => init?.method === "POST");
  expect(JSON.parse(String(call?.[1]?.body)).decisions[0]).toMatchObject({
    identity: "r-1",
    version: 4,
    action: "accept",
  });
});

it("shows an earlier decline of the same title, with its reason (#505)", async () => {
  const row = {
    public_id: "r-2",
    title: "DNA",
    description: "Asked again.",
    state: "requested",
    version: 1,
    asked: 1,
    created_at: "2026-12-03T10:00:00Z",
    updated_at: "2026-12-03T10:00:00Z",
    snoozed_until: null,
    merged_node_id: "",
    decisions: [],
    earlier: { public_id: "r-1", state: "declined", reason: "Covered already." },
  };
  answering({
    "GET /api/studio/requests?state=requested&q=&offset=0": { body: [row] },
    "GET /api/studio/index/nodes": { body: [] },
  });
  renderAt("/studio/requests", <Route path="/studio/requests" element={<RequestsPage />} />);
  await userEvent.click(await screen.findByRole("button", { name: "DNA" }));
  expect(screen.getByText("Asked before and declined: Covered already.")).toBeInTheDocument();
});

it("asks for the decided view with no state, which the queue would refuse empty", async () => {
  const fake = answering({
    "GET /api/studio/requests?q=&offset=0&view=decided": { body: [] },
    "GET /api/studio/index/nodes": { body: [] },
  });
  renderAt(
    "/studio/requests?state=&view=decided",
    <Route path="/studio/requests" element={<RequestsPage />} />,
  );
  await screen.findAllByRole("radio");
  const asked = fake.mock.calls.map(([url]) => String(url));
  expect(asked.some((url) => url.includes("view=decided"))).toBe(true);
  expect(asked.filter((url) => url.includes("state="))).toEqual([]);
});

it("decides with 1 from anywhere in the request, a click in it giving it focus (part 6, D4)", async () => {
  const row = {
    public_id: "r-1",
    title: "DNA",
    description: "Explain base pairing.",
    state: "requested",
    version: 4,
    asked: 2,
    created_at: "2026-11-16T10:00:00Z",
    updated_at: "2026-11-16T10:00:00Z",
    snoozed_until: null,
    merged_node_id: "",
    decisions: [],
  };
  const fake = answering({
    "GET /api/studio/requests?state=requested&q=&offset=0": { body: [row] },
    "GET /api/studio/index/nodes": { body: [] },
    "POST /api/studio/requests/decisions": { body: [{ ...row, state: "accepted", version: 5 }] },
  });
  renderAt("/studio/requests", <Route path="/studio/requests" element={<RequestsPage />} />);
  await userEvent.click(await screen.findByRole("button", { name: "DNA" }));
  await userEvent.click(screen.getByText("Explain base pairing.")); // the panel's own text
  expect(screen.getByRole("group", { name: "The request" })).toHaveFocus();
  await userEvent.keyboard("1");
  const call = fake.mock.calls.find(([, init]) => init?.method === "POST");
  expect(JSON.parse(String(call?.[1]?.body)).decisions[0]).toMatchObject({ action: "accept" });
});

const SUGGESTED = {
  public_id: "r-9",
  title: "Pairing rules",
  description: "Which base pairs with which.",
  state: "requested",
  version: 2,
  asked: 1,
  created_at: "2026-11-16T10:00:00Z",
  updated_at: "2026-11-16T10:00:00Z",
  snoozed_until: null,
  merged_node_id: "",
  decisions: [],
  region: "",
  suggestions: [{ kind: "node", target: "dna", title: "DNA", reason: "Same topic." }],
  grouping_state: "ready",
};
const deciding = (extra: Record<string, unknown> = {}) => {
  const fake = answering({
    "GET /api/studio/requests?state=requested&q=&offset=0": { body: [SUGGESTED] },
    "GET /api/studio/requests?q=&offset=0": { body: [SUGGESTED] },
    "GET /api/studio/requests/facets": {
      body: { states: {}, regions: [{ id: "biology", name: "Biology" }] },
    },
    "GET /api/studio/index/nodes": { body: [{ id: "dna", title: "DNA", draft: null }] },
    ...(extra as Parameters<typeof answering>[0]),
  });
  renderAt("/studio/requests", <Route path="/studio/requests" element={<RequestsPage />} />);
  return fake;
};
const sentTo = (fake: ReturnType<typeof answering>, url: string) =>
  JSON.parse(
    String(fake.mock.calls.find(([to, init]) => to === url && init?.method === "POST")?.[1]?.body),
  );

it("merges into the node a suggestion names, with its reason", async () => {
  const fake = deciding({ "POST /api/studio/requests/decisions": { body: [] } });
  await userEvent.click(await screen.findByRole("button", { name: "Pairing rules" }));
  await userEvent.click(screen.getByRole("button", { name: "Use as merge target" }));
  await userEvent.click(screen.getByRole("button", { name: "Merge" }));
  expect(sentTo(fake, "/api/studio/requests/decisions").decisions[0]).toMatchObject({
    identity: "r-9",
    version: 2,
    action: "merge",
    reason: "Same topic.",
    node_id: "dna",
    target_request: null,
  });
});

it("assigns a region to the chosen requests, and shows a refusal", async () => {
  const fake = deciding({
    "POST /api/studio/requests/region": {
      status: 409,
      body: { code: "CA0600", detail: "This request changed; reload first." },
    },
  });
  await userEvent.click(await screen.findByRole("button", { name: "Pairing rules" }));
  await userEvent.selectOptions(screen.getByLabelText("Assign region"), "biology");
  await userEvent.click(screen.getByRole("button", { name: "Assign region" }));
  expect(await screen.findByText("This request changed; reload first.")).toBeInTheDocument();
  expect(sentTo(fake, "/api/studio/requests/region")).toEqual({
    region: "biology",
    items: [{ identity: "r-9", version: 2 }],
  });
});
