import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route } from "react-router";
import { expect, it } from "vitest";
import { answering, holding, renderAt, signedInAs } from "../../test-kit.fixture";
import { ImplementingPage } from "./ImplementingPage";

it("keeps accepted work separate from published content and opens its normal draft", async () => {
  answering({
    "GET /api/me": signedInAs("author"),
    "GET /api/studio/implementing": {
      body: [
        {
          public_id: "r-1",
          title: "DNA pairing",
          version: 3,
          stage: "writing",
          assignee_id: "u-1",
          assignee: "Ada",
          draft_id: "d-1",
          node_id: "dna-pairing",
          asked: 2,
          stalled: true,
          updated_at: "2026-11-16T10:00:00Z",
        },
      ],
    },
    "GET /api/studio/implementing/team": {
      body: [{ public_id: "u-1", name: "Ada", writing: 1, reviewing: 0 }],
    },
    "GET /api/studio/index": { body: { regions: [] } },
  });
  renderAt(
    "/studio/implementing",
    <Route path="/studio/implementing" element={<ImplementingPage />} />,
  );
  expect(await screen.findByRole("link", { name: "Open draft" })).toHaveAttribute(
    "href",
    "/studio/drafts/d-1",
  );
  expect(screen.getByText("Stalled · 14 days")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("radio", { name: "waiting" }));
  expect(screen.getByText("No accepted requests in this view.")).toBeInTheDocument();
});

const ROW = {
  public_id: "r-2",
  title: "Base pairing",
  version: 4,
  stage: "accepted",
  assignee_id: null,
  assignee: "Unassigned",
  draft_id: null,
  node_id: "",
  asked: 1,
  stalled: false,
  updated_at: "2026-11-16T10:00:00Z",
  stub: { id: "base-pairing", claim: "A pairs with T.", region: "biology", level: "foundations" },
};
const bench = (extra: Parameters<typeof answering>[0] = {}) => {
  const fake = answering({
    "GET /api/me": signedInAs("author"),
    "GET /api/studio/implementing": { body: [ROW] },
    "GET /api/studio/implementing/team": {
      body: [{ public_id: "u-1", name: "Ada", writing: 0, reviewing: 0, can_review: true }],
    },
    "GET /api/studio/index": { body: { regions: [{ id: "biology", name: "Biology" }] } },
    ...extra,
  });
  renderAt(
    "/studio/implementing",
    <Route path="/studio/implementing" element={<ImplementingPage />} />,
  );
  return fake;
};
const posted = (fake: ReturnType<typeof answering>) =>
  fake.mock.calls
    .filter(([, init]) => init?.method === "POST")
    .map(([url, init]) => [url, JSON.parse(String(init?.body))]);

it("assigns the chosen requests, as read, to the member picked", async () => {
  const fake = bench({ "POST /api/studio/implementing/assign": { body: {} } });
  await userEvent.click(await screen.findByRole("checkbox", { name: "Select Base pairing" }));
  await userEvent.selectOptions(screen.getByLabelText("Assign selected"), "u-1");
  await userEvent.click(screen.getByRole("button", { name: "Assign 1 selected" }));
  expect(posted(fake)).toEqual([
    [
      "/api/studio/implementing/assign",
      { items: [{ identity: "r-2", version: 4 }], assignee: "u-1", role: "writer" },
    ],
  ]);
  expect(await screen.findByRole("button", { name: "Assign 0 selected" })).toBeDisabled();
});

it("starts writing from the request's stub, and keeps the form open when refused", async () => {
  const fake = bench({
    "POST /api/studio/implementing/r-2/start": {
      status: 409,
      body: { code: "CA0600", detail: "This request changed; reload first." },
    },
  });
  await userEvent.click(await screen.findByRole("button", { name: "Start writing" }));
  const form = screen.getByRole("form", { name: "Start writing" });
  expect(screen.getByLabelText("Node id")).toHaveValue("base-pairing");
  expect(screen.getByLabelText("Claim")).toHaveValue("A pairs with T.");
  await userEvent.click(screen.getByRole("button", { name: "Create draft" }));
  expect(await screen.findByText("This request changed; reload first.")).toBeInTheDocument();
  expect(form).toBeInTheDocument();
  expect(posted(fake)[0]).toEqual([
    "/api/studio/implementing/r-2/start",
    {
      version: 4,
      node_id: "base-pairing",
      claim: "A pairs with T.",
      region: "biology",
      level: "foundations",
      minutes: 10,
    },
  ]);
});

it("lets one change run at a time, and an assignment closes the start form, as before", async () => {
  const fake = bench({ "POST /api/studio/implementing/assign": { body: {} } });
  const answer = holding(fake, "POST /api/studio/implementing/r-2/start");
  await userEvent.click(await screen.findByRole("checkbox", { name: "Select Base pairing" }));
  await userEvent.click(screen.getByRole("button", { name: "Start writing" }));
  await userEvent.click(screen.getByRole("button", { name: "Create draft" }));
  expect(screen.getByRole("button", { name: "Assign 1 selected" })).toBeDisabled();
  answer({ status: 409, body: { code: "CA0600", detail: "This request changed; reload first." } });
  await screen.findByText("This request changed; reload first.");
  await userEvent.click(screen.getByRole("button", { name: "Assign 1 selected" }));
  await waitFor(() =>
    expect(screen.queryByRole("form", { name: "Start writing" })).not.toBeInTheDocument(),
  );
});
