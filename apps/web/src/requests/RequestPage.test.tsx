import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route } from "react-router";
import { expect, it } from "vitest";
import { answering, onLearnersSite, renderAt, SIGNED_OUT } from "../test-kit.fixture";
import { RequestPage } from "./RequestPage";

it("sends only on explicit submission and opens a private receipt", async () => {
  const receipt = {
    receipt: "receipt-1",
    title: "DNA",
    state: "requested",
    reason: "",
    node_id: "",
  };
  const fake = answering({
    "GET /api/me": SIGNED_OUT,
    "POST /api/requests": { body: receipt },
    "GET /api/requests/receipt-1": { body: receipt },
  });
  renderAt("/request?goal=DNA", <Route path="/request" element={<RequestPage />} />);
  await userEvent.type(
    await screen.findByLabelText("What would you like to learn?"),
    "Base pairing",
  );
  expect(fake.mock.calls.filter(([, init]) => init?.method === "POST")).toHaveLength(0);
  await userEvent.click(screen.getByRole("button", { name: "Send request" }));
  expect(await screen.findByText("Status: requested")).toBeInTheDocument();
  expect(screen.getByText(/Bookmark this page/)).toBeInTheDocument();
});

it("says so where topics cannot be requested, and asks for no receipt", async () => {
  const fake = answering({ "GET /api/me": onLearnersSite(SIGNED_OUT) });
  renderAt("/request?receipt=receipt-1", <Route path="/request" element={<RequestPage />} />);
  expect(await screen.findByText(/lessons are written on another site/)).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Send request" })).toBeNull();
  expect(fake.mock.calls.map(([url]) => url)).toEqual(["/api/me"]);
});
