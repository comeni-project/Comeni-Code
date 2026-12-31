import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { AccessChangeOut, PasswordLinkOut, PersonOut } from "../../api/schema";
import {
  type Answer,
  answering,
  onLearnersSite,
  renderAt,
  signedInAs,
  Where,
} from "../../test-kit.fixture";
import { said } from "./Changes";
import { PeoplePage } from "./PeoplePage";

afterEach(() => vi.unstubAllGlobals());

const ME = signedInAs("operator", "Ada");
const person = (id: string, name: string, more: Partial<PersonOut> = {}): PersonOut => ({
  public_id: id,
  email: `${name.toLowerCase()}@example.org`,
  name,
  role: "author",
  state: "active",
  ...more,
});
const ADA = person("u-1", "Ada", { role: "operator" });
const BO = person("u-2", "Bo");
const CY = person("u-3", "Cy", { state: "deactivated" });
const DEE = person("u-4", "Dee", { state: "not-verified", role: "" });
const TEAM = "/api/people?role=team&q=&page=1";
const LINK: PasswordLinkOut = {
  person: BO,
  link: "https://lab.example/set-password#1-a-b",
  mailed: null,
};
const list = (people: PersonOut[], more = false): Answer => ({
  body: { people, more, team: people.length, learners: 212 },
});

const at = (path: string, extra: Record<string, Answer> = {}) => {
  const fake = answering({
    "GET /api/me": ME,
    [`GET ${TEAM}`]: list([ADA, BO, CY, DEE]),
    ...extra,
  });
  renderAt(
    path,
    <Route
      path="/studio/people"
      element={
        <>
          <PeoplePage />
          <Where />
        </>
      }
    />,
  );
  return fake;
};
const sent = (fake: ReturnType<typeof answering>, key: string) =>
  fake.mock.calls.filter(([url, init]) => `${init?.method ?? "GET"} ${url}` === key);
const rowOf = async (email: string) =>
  (await screen.findByText(email)).closest("tr") as HTMLElement;
const menuOf = async (email: string) => {
  const row = await rowOf(email);
  await userEvent.click(within(row).getByRole("button", { name: "More" }));
  return within(row);
};
const offered = (row: ReturnType<typeof within>) =>
  within(row.getByRole("list"))
    .getAllByRole("button")
    .map((item) => item.textContent);

describe("PeoplePage", () => {
  it("shows how each account stands, and what may be done about it", async () => {
    at("/studio/people");
    expect(offered(await menuOf("bo@example.org"))).toEqual([
      "New password link",
      "History",
      "Deactivate…",
      "Remove…",
    ]);
    expect(offered(await menuOf("cy@example.org"))).toEqual(["Reactivate", "History", "Remove…"]);
    expect(offered(await menuOf("dee@example.org"))).toEqual(["History", "Remove…"]);
    const you = within(await rowOf("ada@example.org"));
    expect(you.getByText("you")).toBeInTheDocument();
    expect(you.queryByRole("button", { name: "More" })).toBeNull();
    expect(within(await rowOf("dee@example.org")).queryByRole("radio")).toBeNull();
    expect(screen.getByRole("tab", { name: "Learners212" })).toBeInTheDocument();
  });

  it("adds a person after showing the address and role back, then shows the link", async () => {
    const fake = at("/studio/people", { "POST /api/people": { status: 201, body: LINK } });
    await userEvent.click(await screen.findByRole("button", { name: "Add a person" }));
    expect(screen.getByLabelText("Email")).toHaveFocus();
    await userEvent.type(screen.getByLabelText("Email"), "bo@example.org");
    const roles = within(screen.getByRole("group", { name: "Role for the new person" }));
    expect(roles.getByRole("radio", { name: "Learner" })).toBeChecked();
    await userEvent.click(roles.getByRole("radio", { name: "Reviewer" }));
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(screen.getByText(/^Add/, { selector: "p" })).toHaveTextContent(
      "Add bo@example.org as reviewer?",
    );
    expect(sent(fake, "POST /api/people")).toHaveLength(0);
    expect(screen.getByRole("button", { name: "Add" })).toHaveFocus();
    await userEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(await screen.findByLabelText("The link")).toHaveValue(LINK.link);
    expect(screen.getByText(/This site sends no mail/)).toBeInTheDocument();
    expect(sent(fake, "POST /api/people")[0]?.[1]?.body).toBe(
      '{"email":"bo@example.org","name":"","role":"reviewer"}',
    );
    await userEvent.click(screen.getByRole("button", { name: "Done" }));
    expect(screen.queryByLabelText("The link")).toBeNull();
  });

  it("goes back to the form when the address is refused", async () => {
    const detail = "bo@example.org has a deactivated account. Reactivate it, or remove it first.";
    at("/studio/people", { "POST /api/people": { status: 409, body: { detail, code: "CA0107" } } });
    await userEvent.click(await screen.findByRole("button", { name: "Add a person" }));
    await userEvent.type(screen.getByLabelText("Email"), "bo@example.org");
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    await userEvent.click(screen.getByRole("button", { name: "Add" }));
    expect(await screen.findByText(detail)).toBeInTheDocument();
    expect(screen.getByLabelText("Email")).toHaveValue("bo@example.org");
  });

  it("makes a new link, and says when mailing it failed", async () => {
    at("/studio/people", { "POST /api/people/u-2/link": { body: { ...LINK, mailed: false } } });
    const bo = await menuOf("bo@example.org");
    await userEvent.click(bo.getByRole("button", { name: "New password link" }));
    expect(await screen.findByText(/Mailing it failed/)).toBeInTheDocument();
    const more = bo.getByRole("button", { name: "More" });
    expect(more).toHaveAttribute("aria-expanded", "false");
    expect(more).toHaveFocus();
  });

  it("copies the link", async () => {
    at("/studio/people", { "POST /api/people/u-2/link": { body: LINK } });
    const user = userEvent.setup();
    await user.click(within(await rowOf("bo@example.org")).getByRole("button", { name: "More" }));
    await user.click(screen.getByRole("button", { name: "New password link" }));
    await user.click(await screen.findByRole("button", { name: "Copy" }));
    expect(await screen.findByRole("button", { name: "Copied" })).toBeInTheDocument();
    expect(await navigator.clipboard.readText()).toBe(LINK.link);
  });

  it.each([
    ["Deactivate…", "Deactivate", "deactivate", /Nothing is lost/],
    ["Remove…", "Remove", "remove", /deleted for good/],
  ])("asks before %s", async (item, go, step, warns) => {
    const key = `POST /api/people/u-2/${step}`;
    const fake = at("/studio/people", {
      [key]: { status: 204 },
      "POST /api/people/u-2/link": { body: LINK },
    });
    const bo = await menuOf("bo@example.org");
    await userEvent.click(bo.getByRole("button", { name: "New password link" }));
    await screen.findByLabelText("The link");
    await menuOf("bo@example.org");
    await userEvent.click(bo.getByRole("button", { name: item }));
    expect(screen.getByText(warns)).toBeInTheDocument();
    expect(sent(fake, key)).toHaveLength(0);
    await userEvent.click(screen.getByRole("button", { name: go }));
    await waitFor(() => expect(sent(fake, key)).toHaveLength(1));
    await waitFor(() => expect(screen.queryByText(warns)).toBeNull());
    expect(screen.queryByLabelText("The link")).toBeNull(); // it stopped working with the change
  });

  it("saves a role once, however many the arrow keys pass", async () => {
    const key = "POST /api/people/u-2/role";
    const fake = at("/studio/people", { [key]: { status: 204 } });
    const bo = within(await rowOf("bo@example.org"));
    bo.getByRole("radio", { name: "Author" }).focus();
    await userEvent.keyboard("{ArrowRight}{ArrowRight}");
    expect(bo.getByRole("radio", { name: "Operator" })).toBeChecked();
    expect(screen.getByText("Make Bo operator?")).toBeInTheDocument();
    expect(sent(fake, key)).toHaveLength(0);
    await userEvent.keyboard("{ArrowLeft}{ArrowLeft}");
    expect(screen.queryByText(/^Make Bo/)).toBeNull(); // back where it was
    await userEvent.keyboard("{ArrowRight}");
    await userEvent.click(screen.getByRole("button", { name: "Change role" }));
    await waitFor(() => expect(sent(fake, key)).toHaveLength(1));
    expect(sent(fake, key)[0]?.[1]?.body).toBe('{"role":"reviewer"}');
  });

  it("keeps the stored role when a change is refused", async () => {
    const detail = "The site needs an operator who can sign in.";
    at("/studio/people", {
      "POST /api/people/u-1/role": { status: 409, body: { detail, code: "CA0108" } },
    });
    const you = within(await rowOf("ada@example.org"));
    await userEvent.click(you.getByRole("radio", { name: "Learner" }));
    expect(screen.getByText(/You will no longer run this site/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Change role" }));
    expect(await screen.findByText(detail)).toBeInTheDocument();
    expect(you.getByRole("radio", { name: "Operator" })).toBeChecked();
  });

  it("offers no Author where lessons are not written, but shows who is one", async () => {
    at("/studio/people", { "GET /api/me": onLearnersSite(ME) });
    const bo = within(await rowOf("bo@example.org"));
    expect(bo.getByRole("radio", { name: "Author" })).toBeChecked();
    const you = within(await rowOf("ada@example.org"));
    expect(you.queryByRole("radio", { name: "Author" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Add a person" }));
    expect(screen.queryByText(/Authors write/)).toBeNull();
  });

  it("searches once typing rests, and keeps the box's focus", async () => {
    const found = "GET /api/people?role=team&q=bo&page=1";
    const fake = at("/studio/people", { [found]: list([BO]) });
    await screen.findByText("ada@example.org");
    const box = screen.getByRole("searchbox");
    await userEvent.type(box, "bo");
    await waitFor(() => expect(screen.queryByText("ada@example.org")).toBeNull());
    expect(sent(fake, "GET /api/people?role=team&q=b&page=1")).toHaveLength(0);
    expect(box).toHaveFocus();
    expect(screen.getByTestId("where")).toHaveTextContent("/studio/people?q=bo");
  });

  it("turns the learners' pages", async () => {
    const learners = (page: number) => `GET /api/people?role=learner&q=&page=${page}`;
    at("/studio/people?tab=learners", {
      [learners(1)]: list([person("u-8", "Eve", { role: "" })], true),
      [learners(2)]: list([person("u-9", "Fay", { role: "" })]),
    });
    await screen.findByText("eve@example.org");
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText("fay@example.org")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
  });

  it("opens one person's history, and older changes on asking", async () => {
    const change = (id: number, kind: AccessChangeOut["kind"]): AccessChangeOut => ({
      id,
      kind,
      at: "2026-12-30T10:00:00Z",
      who: "Bo",
      role_from: "",
      role_to: "author",
      by: "Ada",
    });
    at("/studio/people", {
      "GET /api/people/changes?account=u-2": { body: { changes: [change(9, "link")], more: true } },
      "GET /api/people/changes?account=u-2&before=9": {
        body: { changes: [change(4, "added")], more: false },
      },
    });
    const bo = await menuOf("bo@example.org");
    await userEvent.click(bo.getByRole("button", { name: "History" }));
    expect(await screen.findByText("Ada made Bo a password link")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Show older" }));
    expect(await screen.findByText("Ada added Bo as author")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show older" })).toBeNull();
  });
});

describe("a change, in words", () => {
  const change = { id: 1, at: "", who: "Bo", role_from: "author", role_to: "", by: null };
  it("names the command line, and a learner", () => {
    expect(said({ ...change, kind: "role" })).toBe(
      "The command line changed Bo from author to learner",
    );
  });
});
