import { useMutation } from "@tanstack/react-query";
import { act, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { lazy, Suspense } from "react";
import { Link, Navigate, Route, useLocation, useNavigate, useSearchParams } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { forgetRelease, heard } from "../api/release";
import { keptHere } from "../learner/shared";
import { renderAt } from "../test-kit.fixture";
import { reload } from "./leave";
import { loadStudio, MoveToNewRelease, StudioFailed } from "./NewRelease";

vi.mock("./leave", () => ({ leave: vi.fn(), reload: vi.fn() }));
vi.mock("../learner/shared", () => ({ keptHere: vi.fn() }));

const serves = (release: number) =>
  heard(new Response("{}", { headers: { "Comeni-Code-Release": String(release) } }));

beforeEach(() => {
  document.head.innerHTML = '<meta name="code-release" content="1">';
  vi.mocked(keptHere).mockResolvedValue(true);
});
afterEach(() => {
  document.head.innerHTML = "";
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.mocked(reload).mockClear();
  sessionStorage.clear();
  forgetRelease();
});

let saved: () => void = () => {};
function Page() {
  const go = useNavigate();
  const { pathname } = useLocation();
  const [tidy, search] = useSearchParams();
  const save = useMutation({ mutationFn: () => new Promise<void>((done) => (saved = done)) });
  return (
    <>
      <MoveToNewRelease />
      <Link to="/b">next</Link>
      <Link to="/old">redirected</Link>
      <Link to="/tidy">tidied</Link>
      {pathname === "/old" && <Navigate replace to="/b" />}
      {pathname === "/tidy" && !tidy.has("tidy") && <Navigate replace to="/tidy?tidy=1" />}
      <button type="button" onClick={() => search({ q: "x" })}>
        search
      </button>
      <button type="button" onClick={() => go("/c", { replace: true })}>
        replace
      </button>
      <button type="button" onClick={() => save.mutate()}>
        save
      </button>
    </>
  );
}
const page = () => renderAt("/a", <Route path="*" element={<Page />} />);
const press = (name: string) => userEvent.click(screen.getByText(name));
const rest = (ms = 30) => act(() => new Promise((done) => setTimeout(done, ms)));

describe("an open page and a new release", () => {
  it("loads again once a link is followed, and not before", async () => {
    page();
    serves(2);
    await rest();
    expect(reload).not.toHaveBeenCalled();
    await press("next");
    await waitFor(() => expect(reload).toHaveBeenCalledOnce());
  });

  it.each(["redirected", "tidied"])("does so when the link's page is %s", async (link) => {
    page();
    serves(2);
    await press(link);
    await waitFor(() => expect(reload).toHaveBeenCalledOnce());
  });

  it("waits for a save begun while it asked what is kept", async () => {
    let answer: (kept: boolean) => void = () => {};
    vi.mocked(keptHere).mockReturnValueOnce(new Promise((done) => (answer = done)));
    page();
    serves(2);
    await press("next");
    await press("save");
    await act(async () => answer(true));
    await rest();
    expect(reload).not.toHaveBeenCalled();
    act(() => saved());
    await waitFor(() => expect(reload).toHaveBeenCalledOnce());
  });

  it("stays while the release is its own", async () => {
    page();
    serves(1);
    await press("next");
    await rest();
    expect(reload).not.toHaveBeenCalled();
  });

  it.each(["search", "replace"])("does not take a %s for a link", async (what) => {
    page();
    serves(2);
    await press(what);
    await rest();
    expect(reload).not.toHaveBeenCalled();
  });

  it("waits for what is being saved", async () => {
    page();
    serves(2);
    await press("save");
    await press("next");
    await rest();
    expect(reload).not.toHaveBeenCalled();
    act(() => saved());
    await waitFor(() => expect(reload).toHaveBeenCalledOnce());
  });

  it("leaves a page alone once its reader may have begun something", async () => {
    page();
    serves(2);
    await press("save");
    await press("next");
    vi.spyOn(performance, "now").mockReturnValue(performance.now() + 10_000);
    act(() => saved());
    await rest();
    expect(reload).not.toHaveBeenCalled();
  });

  it("stays where answers are held only in the page", async () => {
    vi.mocked(keptHere).mockResolvedValue(false);
    page();
    serves(2);
    await press("next");
    await rest();
    expect(reload).not.toHaveBeenCalled();
  });

  it("stays where it could not remember having tried", async () => {
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("refused");
    });
    page();
    serves(2);
    await press("next");
    await rest();
    expect(reload).not.toHaveBeenCalled();
  });

  it("tries once for each release", async () => {
    sessionStorage.setItem("code-release", "2");
    page();
    serves(2);
    await press("next");
    await rest();
    expect(reload).not.toHaveBeenCalled();
    serves(3);
    await press("tidied");
    await waitFor(() => expect(reload).toHaveBeenCalledOnce());
  });
});

describe("Studio's own script", () => {
  const answers = (release: string) =>
    vi.stubGlobal("fetch", () =>
      Promise.resolve(new Response("{}", { headers: { "Comeni-Code-Release": release } })),
    );
  const studio = () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const gone = () => Promise.reject(new TypeError("Failed to fetch a dynamic import"));
    const Broken = lazy(() => loadStudio<{ default: () => null }>(gone));
    const element = (
      <StudioFailed>
        <Suspense fallback={null}>
          <Broken />
        </Suspense>
      </StudioFailed>
    );
    renderAt("/studio", <Route path="*" element={element} />);
  };
  const said = () => screen.findByText("Studio could not be opened");

  it("loads the page again when a new release took it away", async () => {
    answers("2");
    studio();
    await waitFor(() => expect(reload).toHaveBeenCalledOnce());
    expect(screen.queryByText("Studio could not be opened")).toBeNull();
  });

  it("says so where the page's answers would be lost", async () => {
    vi.mocked(keptHere).mockResolvedValue(false);
    answers("2");
    studio();
    expect(await said()).toBeInTheDocument();
    expect(reload).not.toHaveBeenCalled();
  });

  it("says so once it has been tried", async () => {
    sessionStorage.setItem("code-release", "2");
    answers("2");
    studio();
    expect(await said()).toBeInTheDocument();
    expect(reload).not.toHaveBeenCalled();
  });

  it("says so when it is only the network, with a way to try again", async () => {
    vi.stubGlobal("fetch", () => Promise.reject(new Error("offline")));
    studio();
    expect(await said()).toBeInTheDocument();
    expect(reload).not.toHaveBeenCalled();
    await press("Try again");
    expect(reload).toHaveBeenCalledOnce();
  });
});
