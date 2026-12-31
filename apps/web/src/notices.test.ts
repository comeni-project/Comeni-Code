// What the web app may send on, and that the page says it (self-hosting part 6, L8).
import { describe, expect, it } from "vitest";
import rules from "../../../ops/release/licences.json";
import { type Bundled, installed, notices, type Rules } from "../scripts/notices";

const RULES: Rules = { accepted: ["MIT"], byHand: { web: [], webStyles: [] } };
const good: Bundled = { name: "good", version: "1.0", identifier: "MIT", text: "Permission is…" };
const made = (bundled: Bundled[], own: Rules = RULES) =>
  notices(bundled, own, () => "the text we keep", installed);
const keeping = (name: string): Rules => ({
  ...RULES,
  byHand: { web: [{ package: name, licence: "MIT", text: "x" }], webStyles: [] },
});

describe("the web app's notices", () => {
  it("name each package with its licence and its text", () => {
    expect(made([good])).toBe("good 1.0: MIT\n\nPermission is…\n");
  });

  it.each([
    [{ ...good, identifier: "GPL-3.0-only" }, "nobody accepted"],
    [{ ...good, identifier: null }, "nobody accepted"],
    [{ ...good, text: null }, "no licence text"],
    [{ ...good, text: "  \n" }, "no licence text"],
  ])("stop the build for one that cannot be sent on", (odd, said) => {
    expect(() => made([odd])).toThrow(said);
  });

  it("keep a text for one that ships none, and only while it does", () => {
    expect(made([{ ...good, text: null }], keeping("good"))).toContain("the text we keep");
    expect(() => made([good], keeping("good"))).toThrow("a text of its own");
    expect(() => made([], keeping("good"))).toThrow("not here");
  });

  it("have the fonts and the base styles, which the bundler's report leaves out", () => {
    const own = { ...rules, byHand: { ...rules.byHand, web: [] } };
    const text = made([], own);
    for (const name of ["lexend", "geist-mono"])
      expect(text).toContain(`@fontsource-variable/${name}`);
    expect(text).toContain("SIL OPEN FONT LICENSE");
    expect(text).toMatch(/^tailwindcss /m);
  });
});
