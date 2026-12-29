import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route } from "react-router";
import { expect, it } from "vitest";
import { answering, renderAt } from "../../test-kit.fixture";
import { SkeletonsPage } from "./SkeletonsPage";

it("requires human mapping selection and a note before creating requested items", async () => {
  const made = {
    public_id: "i-1",
    state: "ready",
    version: 1,
    code: "",
    source_kind: "openstax",
    source_url: "https://openstax.org/books/biology-2e",
    source_version: "2e",
    licence: "CC BY",
    outline: "DNA pairing",
    result: {
      stubs: [
        {
          id: "pairing",
          title: "DNA pairing",
          claim: "Pair complementary bases.",
          region: "biology",
          level: "introductory",
          needs: [],
        },
      ],
    },
    scores: [],
    mappings: {},
    sent: {},
  };
  const fake = answering({
    "GET /api/studio/skeletons": { body: [made] },
    "GET /api/studio/skeletons/i-1": { body: made },
    "GET /api/studio/index/nodes": { body: [] },
    "POST /api/studio/skeletons/i-1/send": {
      body: { ...made, version: 2, sent: { pairing: "r-1" } },
    },
  });
  renderAt(
    "/studio/skeletons?import=i-1",
    <Route path="/studio/skeletons" element={<SkeletonsPage />} />,
  );
  await screen.findByRole("checkbox", { name: "Select DNA pairing" });
  expect(screen.getByRole("combobox", { name: "Previous outlines" })).toBeInTheDocument();
  await userEvent.click(screen.getByRole("checkbox", { name: "Select DNA pairing" }));
  expect(screen.getByRole("button", { name: "Send 1 selected to Requests" })).toBeDisabled();
  await userEvent.type(
    screen.getByLabelText("Mapping review note"),
    "Reviewed the claim and needs.",
  );
  await userEvent.click(screen.getByRole("button", { name: "Send 1 selected to Requests" }));
  const request = fake.mock.calls.find(([, init]) => init?.method === "POST");
  expect(JSON.parse(String(request?.[1]?.body))).toMatchObject({
    version: 1,
    mappings: { pairing: { action: "new" } },
    note: "Reviewed the claim and needs.",
  });
});

it("imports an outline once its use is confirmed, and opens what it proposes", async () => {
  const made = {
    public_id: "i-2",
    state: "queued",
    version: 1,
    code: "",
    source_kind: "carpentries",
    source_url: "https://swcarpentry.github.io/shell-novice",
    source_version: "2026",
    licence: "CC BY",
    outline: "1. Files",
    result: null,
    scores: [],
    mappings: {},
    sent: {},
  };
  const fake = answering({
    "GET /api/studio/skeletons": { body: [] },
    "GET /api/studio/index/nodes": { body: [] },
    "POST /api/studio/skeletons": { body: made },
    "GET /api/studio/skeletons/i-2": { body: made },
  });
  renderAt("/studio/skeletons", <Route path="/studio/skeletons" element={<SkeletonsPage />} />);
  await userEvent.selectOptions(await screen.findByLabelText("Outline source"), "carpentries");
  await userEvent.type(screen.getByLabelText("Source URL"), made.source_url);
  await userEvent.type(screen.getByLabelText("Source version"), "2026");
  await userEvent.type(screen.getByLabelText("Licence"), "CC BY");
  await userEvent.type(screen.getByLabelText("Paste the outline"), "1. Files");
  const propose = screen.getByRole("button", { name: "Propose stubs" });
  expect(propose).toBeDisabled();
  await userEvent.click(screen.getByLabelText(/I confirm this outline/));
  await userEvent.click(propose);
  expect(await screen.findByText("Proposing and scoring stubs…")).toBeInTheDocument();
  const sent = fake.mock.calls.find(([, init]) => init?.method === "POST");
  expect(JSON.parse(String(sent?.[1]?.body))).toMatchObject({
    kind: "carpentries",
    version: "2026",
    rights: true,
  });
});

it("keeps an outline being typed while an earlier import is looked at", async () => {
  const earlier = {
    public_id: "i-3",
    state: "ready",
    version: 1,
    code: "",
    source_kind: "openstax",
    source_url: "https://openstax.org/books/biology-2e",
    source_version: "2e",
    licence: "CC BY",
    outline: "DNA",
    result: { stubs: [] },
    scores: [],
    mappings: {},
    sent: {},
  };
  answering({
    "GET /api/studio/skeletons": { body: [earlier] },
    "GET /api/studio/skeletons/i-3": { body: earlier },
    "GET /api/studio/index/nodes": { body: [] },
  });
  renderAt("/studio/skeletons", <Route path="/studio/skeletons" element={<SkeletonsPage />} />);
  await userEvent.type(await screen.findByLabelText("Paste the outline"), "1. Cells");
  await userEvent.selectOptions(screen.getByLabelText("Previous outlines"), "i-3");
  await screen.findByText("Imported outline");
  await userEvent.click(screen.getByRole("button", { name: "Import another outline" }));
  expect(await screen.findByLabelText("Paste the outline")).toHaveValue("1. Cells");
});
