import { screen } from "@testing-library/react";
import { Route } from "react-router";
import { expect, it } from "vitest";
import { DRAFT_LABELS } from "../../api/vocabulary";
import { renderAt } from "../../test-kit.fixture";
import { DraftsTable } from "../drafts/DraftsTable";
import { Header } from "./Header";

const DRAFT = { public_id: "d-1", state: "open", revision: 2, saved_at: null } as never;
const NODE = {
  region: "molecular-biology",
  title: "DNA and genes",
  level: "introductory",
} as never;

it("says a draft's state by its one label: an open draft is Open (S4)", () => {
  renderAt("/", <Route path="/" element={<Header draft={DRAFT} node={NODE} />} />);
  expect(screen.getByText("Open")).toBeInTheDocument();
  expect(screen.queryByText("Draft")).not.toBeInTheDocument();
});

it("labels each state as the drafts table does", () => {
  expect(DRAFT_LABELS).toEqual({
    open: "Open",
    submitted: "In review",
    approved: "Approved",
    landed: "Landed",
    discarded: "Discarded",
  });
  const row = {
    ...(DRAFT as object),
    node_id: "dna",
    folder: "biology/dna",
    contributors: [],
  } as never;
  renderAt("/", <Route path="/" element={<DraftsTable drafts={[row]} />} />);
  expect(screen.getByText("Open")).toBeInTheDocument();
});
