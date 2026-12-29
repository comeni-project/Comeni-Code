import { screen, waitFor } from "@testing-library/react";
import { Route } from "react-router";
import { expect, it } from "vitest";
import { answering, renderAt } from "../test-kit.fixture";
import { RouteWords } from "./ConnectingWords";

const text = (key: string, kind: string, words: string) => ({
  key,
  kind,
  text: words,
  state: "ready",
  version: 1,
  flags: [],
  origin: "model",
  context: {},
});

const bundle = (state: string, origin = "model") => ({
  public_id: "b-1",
  state,
  code: "",
  goals: ["dna"],
  texts: [
    {
      key: "introduction",
      kind: "introduction",
      text: "Learn how bases pair.",
      state: "ready",
      version: 1,
      flags: [],
      origin,
      context: {},
    },
  ],
});

const show = (stops = ["dna"]) =>
  renderAt("/", <Route path="/" element={<RouteWords goals={["dna"]} stops={stops} />} />);

const asked = (fake: ReturnType<typeof answering>, key: string) =>
  fake.mock.calls.filter(([url, init]) => `${init?.method ?? "GET"} ${url}` === key).length;

it("marks generated route text as unreviewed AI text, and asks nothing more once ready", async () => {
  const fake = answering({ "POST /api/routes/text": { body: bundle("ready") } });
  show();
  expect(await screen.findByText("Learn how bases pair.")).toBeInTheDocument();
  expect(screen.getByText("AI connecting text · not yet reviewed")).toBeInTheDocument();
  expect(asked(fake, "GET /api/routes/text/b-1")).toBe(0);
});

it("never calls a person's unreviewed text AI text (#500)", async () => {
  answering({ "POST /api/routes/text": { body: bundle("ready", "person") } });
  show();
  expect(await screen.findByText("Not yet reviewed")).toBeInTheDocument();
  expect(screen.queryByText(/AI connecting text/)).not.toBeInTheDocument();
});

it("stops asking when the bundle cannot be read (#503)", async () => {
  const fake = answering({
    "POST /api/routes/text": { body: bundle("queued") },
    "GET /api/routes/text/b-1": { status: 500, body: { code: "CA0000", detail: "Down." } },
  });
  show();
  await waitFor(() => expect(asked(fake, "GET /api/routes/text/b-1")).toBe(1));
  await new Promise((done) => setTimeout(done, 1700));
  expect(asked(fake, "GET /api/routes/text/b-1")).toBe(1);
});

it("asks with goals only, and shows only the bridges between its own consecutive stops", async () => {
  const fake = answering({
    "POST /api/routes/text": {
      body: {
        ...bundle("ready"),
        texts: [
          text("bridge/bases/pairs", "bridge", "From bases to pairs."),
          text("bridge/pairs/dna", "bridge", "From pairs to DNA."),
          text("bridge/cells/dna", "bridge", "From cells to DNA."),
        ],
      },
    },
  });
  show(["pairs", "dna"]);
  expect(await screen.findByText("From pairs to DNA.")).toBeInTheDocument();
  expect(screen.queryByText("From bases to pairs.")).not.toBeInTheDocument();
  expect(screen.queryByText("From cells to DNA.")).not.toBeInTheDocument();
  const [, init] = fake.mock.calls.find(([url]) => url === "/api/routes/text") ?? [];
  expect(JSON.parse(String(init?.body))).toEqual({ goals: ["dna"] });
});
