import { afterEach, describe, expect, it, vi } from "vitest";
import { getJson } from "./client";
import { forgetRelease, newerRelease } from "./release";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
  forgetRelease();
});

const answered = async (mine: string, header?: string, status = 200) => {
  vi.stubEnv("VITE_CODE_RELEASE", mine);
  const headers = header === undefined ? {} : { "Comeni-Code-Release": header };
  vi.stubGlobal("fetch", () => Promise.resolve(new Response("{}", { status, headers })));
  await getJson("/api/me").catch(() => {});
  return newerRelease();
};

describe("the release an answer names", () => {
  it("is news when it is not this page's", async () => {
    expect(await answered("1", "2")).toBe(2);
    expect(await answered("3", "2")).toBe(2); // a site put back
  });
  it("is heard on a refusal too", async () => expect(await answered("1", "2", 401)).toBe(2));
  it("is no news when it is the same", async () => expect(await answered("2", "2")).toBeNull());
  it("is unknown without a header", async () => expect(await answered("1")).toBeNull());
  it("is nothing to a development build", async () => expect(await answered("0", "2")).toBeNull());
});
