import { useMutation } from "@tanstack/react-query";
import { act, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { lazy, Suspense } from "react";
import { Link, Route, useNavigate, useSearchParams } from "react-router";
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
  vi.stubEnv("VITE_CODE_RELEASE", "1");
  vi.mocked(keptHere).mockResolvedValue(true);
});
afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  vi.mocked(reload).mockClear();
  sessionStorage.clear();
  forgetRelease();
});

let saved: () => void = () => {};
function Page() {
  const go = useNavigate();
  const [, search] = useSearchParams();
  const save = useMutation({ mutationFn: () => new Promise<void>((done) => (saved = done)) });
  return (
    <>
      <MoveToNewRelease />
      <Link to="/b">next</Link>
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
    await press("search"); // still at /b
    await userEvent.click(screen.getByText("replace"));
    await press("next");
    await waitFor(() => expect(reload).toHaveBeenCalledOnce());
  });
});

const gone = () => Promise.reject(new TypeError("Failed to fetch dynamically imported module"));
const Broken = lazy(() => loadStudio<{ default: () => null }>(gone));

describe("Studio's own script", () => {
  const answers = (release: string) =>
    vi.stubGlobal("fetch", () =>
      Promise.resolve(new Response("{}", { headers: { "Comeni-Code-Release": release } })),
    );

  it("loads the page again when a new release took it away", async () => {
    answers("2");
    void loadStudio(gone);
    await waitFor(() => expect(reload).toHaveBeenCalledOnce());
  });

  it("fails plainly when it is only the network", async () => {
    vi.stubGlobal("fetch", () => Promise.reject(new Error("offline")));
    await expect(loadStudio(gone)).rejects.toThrow();
    expect(reload).not.toHaveBeenCalled();
  });

  it("says so, with a way to try again", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    vi.stubGlobal("fetch", () => Promise.reject(new Error("offline")));
    renderAt(
      "/studio",
      <Route
        path="*"
        element={
          <StudioFailed>
            <Suspense fallback={null}>
              <Broken />
            </Suspense>
          </StudioFailed>
        }
      />,
    );
    expect(await screen.findByText("Studio could not be opened")).toBeInTheDocument();
    await press("Try again");
    expect(reload).toHaveBeenCalledOnce();
  });
});
