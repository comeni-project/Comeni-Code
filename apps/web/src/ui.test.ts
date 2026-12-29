// @vitest-environment node
// One of each control, and one needs walk (part 11 spec, W6). By source, over the app outside
// ui/ (where the controls are) and graph/ (where the walk is); tests and fixtures are not read.
// Each exception is named here, with why.
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = import.meta.dirname;
const NOT_APP = /\.test\.tsx?$|\.fixture\.tsx?$|\.d\.ts$|^test-kit\.tsx$|^test-setup\.ts$/;

/** A radio or a pressed button that is not a segmented control is a control of its own kind (an
 * answer's options, choice cards, a list to pick from), and says so where it is written, in the
 * four lines above it: `own control: <why>`. */
const OWN = /own control: \S/;

/** Files that read a stop's or a topic's needs to draw them: reading is not walking. */
const READERS = new Set([
  "node/RouteStrip.tsx",
  "route/UpNext.tsx",
  "route/StopPanel.tsx",
  "node/NodePage.tsx",
  "studio/skeletons/SkeletonsPage.tsx",
  "studio/requests/ProposalDetails.tsx",
  "studio/review/BlockPanel.tsx",
  "studio/land/ReadyTable.tsx",
]);

function appFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return appFiles(path);
    return /\.tsx?$/.test(entry.name) && !NOT_APP.test(entry.name) ? [path] : [];
  });
}

/** The app's files outside a folder, by path from src: as code (no comments), and as written. */
function sources(root: string, outside: string): [string, string, string][] {
  return appFiles(root)
    .map((file) => [relative(root, file), readFileSync(file, "utf8")] as [string, string])
    .filter(([path]) => !path.startsWith(`${outside}/`))
    .map(([path, text]) => [
      path,
      text.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1"),
      text,
    ]);
}

/** The lines of `text` a pattern matches with no `own control:` in the four lines above. */
function unmarked(text: string, pattern: RegExp): number[] {
  const lines = text.split("\n");
  return lines.flatMap((line, at) =>
    pattern.test(line) && !lines.slice(Math.max(0, at - 4), at).some((above) => OWN.test(above))
      ? [at + 1]
      : [],
  );
}

const TAB = /role=\{?["'`]tab(list)?["'`]/;
const SEGMENTED = /aria-pressed|role=\{?["'`]radiogroup["'`]|type=\{?["'`]radio["'`]/;

/** Hand-made controls: each found as `path: what`. */
function controls(root: string): string[] {
  const found: string[] = [];
  for (const [path, code, written] of sources(root, "ui")) {
    if (TAB.test(code)) found.push(`${path}: a tab bar of its own`);
    for (const line of unmarked(written, SEGMENTED))
      found.push(`${path}:${line}: a segmented control of its own`);
    for (const label of code.matchAll(/<label\b[^>]*>([\s\S]*?)<\/label>/g)) {
      const inside = label[1] as string;
      if (/<(textarea|select)\b|<input\b(?![^>]*type="(checkbox|radio|file)")/.test(inside))
        found.push(`${path}: a label around its control, not a Field`);
    }
    if (/<label\b[^>]*\bhtmlFor=/.test(code))
      found.push(`${path}: a label naming its control, not a Field`);
  }
  return found;
}

const NEEDS = /needed_by|\.needs\b|\bneeds\s*[,}]|\.neededBy\(/;

/** Walks over the needs outside the one graph: each found as `path: what`. */
function walks(root: string): string[] {
  const found: string[] = [];
  for (const [path, code] of sources(root, "graph")) {
    if (READERS.has(path) || !NEEDS.test(code)) continue;
    if (/\.(pop|shift)\(\)/.test(code)) found.push(`${path}: keeps a walk's stack or queue`);
    for (const statement of code.split(/;|\n\s*\n/)) {
      if (NEEDS.test(statement) && /new (Map|Set)\b|\.push\(|\.add\(/.test(statement)) {
        found.push(`${path}: fills a collection from the needs`);
        break;
      }
    }
  }
  return found;
}

describe("the guards see what they say", () => {
  it("a tab bar written with braces, a radio with no reason, and a queue over needs", () => {
    expect(TAB.test('role={"tab"}')).toBe(true);
    expect(unmarked('<input\n  type="radio"\n/>', SEGMENTED)).toEqual([2]);
    expect(unmarked('<input\n  // own control: an answer\n  type="radio"\n/>', SEGMENTED)).toEqual(
      [],
    );
    expect(NEEDS.test("const { needs } = topic")).toBe(true);
    expect(NEEDS.test("graph.neededBy(id)")).toBe(true);
  });
});

describe("one of each control", () => {
  it("draws tabs, segmented controls and fields only through ui/", () => {
    expect(controls(SRC)).toEqual([]);
  });

  it("names each reader that is still a file", () => {
    const paths = new Set(appFiles(SRC).map((file) => relative(SRC, file)));
    expect([...READERS].filter((path) => !paths.has(path))).toEqual([]);
  });
});

/** An answer's kind asked by its word: what the answer tables are keyed by instead (part 2 of
 * the second audit, K4). "choice", "number" and "order" are only answers' kinds; "figure" and
 * "sequence" are blocks' too, so those count when what holds the kind holds an answer. */
const ONLY_ANSWERS = "choice|number|order";
const SHARED = "figure|sequence";
const HOLDS = "answer|held|ask|value|asked";
const ANSWER_KIND = new RegExp(
  [
    `(?:\\.kind|\\bkind)\\s*[!=]==\\s*["'](?:${ONLY_ANSWERS})["']`,
    `["'](?:${ONLY_ANSWERS})["']\\s*[!=]==\\s*(?:[\\w?.]+\\.)?kind\\b`,
    `\\b(?:${HOLDS})\\??\\.kind\\s*[!=]==\\s*["'](?:${SHARED})["']`,
    `["'](?:${SHARED})["']\\s*[!=]==\\s*\\b(?:${HOLDS})\\??\\.kind\\b`,
    `\\bcase\\s+["'](?:${ONLY_ANSWERS})["']\\s*:`,
  ].join("|"),
);
/** The tables themselves, and the figures' own kinds (a table's columns are numbers too). */
const TABLES = new Set(["body/grading.ts", "node/answering.tsx", "figures/TableFigure.tsx"]);

function askedKinds(root: string): string[] {
  const found: string[] = [];
  for (const [path, code] of sources(root, "ui")) {
    if (TABLES.has(path)) continue;
    code.split("\n").forEach((line, at) => {
      if (ANSWER_KIND.test(line)) found.push(`${path}:${at + 1}: asks an answer's kind`);
    });
  }
  return found;
}

describe("one table per answer kind", () => {
  it("sees an answer's kind asked by its word", () => {
    for (const line of [
      'if (question.answer.kind === "choice") {',
      'answer.kind !== "figure"',
      'held.kind === "order"',
      'if (kind === "number")',
      '"choice" === q.kind',
      'case "order":',
      'ask.kind === "sequence"',
    ])
      expect(ANSWER_KIND.test(line), line).toBe(true);
    expect(ANSWER_KIND.test('block.kind === "figure"')).toBe(false);
    expect(ANSWER_KIND.test('props.kind === "figure"')).toBe(false);
  });

  it("is asked of the tables, never by a kind's word", () => {
    expect(askedKinds(SRC)).toEqual([]);
  });
});

describe("one walk", () => {
  it("walks the needs only in graph/RouteGraph", () => {
    expect(walks(SRC)).toEqual([]);
  });
});

/** Every page a router names sets its title (part 6, D2): learner pages call `usePageTitle`; Studio's
 * shell names each Studio page from STUDIO_PAGES. */
describe("every page has a title", () => {
  it("calls usePageTitle in each page App.tsx routes to, and in Studio's shell", () => {
    const app = readFileSync(join(SRC, "App.tsx"), "utf8");
    const imported = new Map(
      [...app.matchAll(/import \{ ([^}]+) \} from "(\.[^"]+)";/g)].flatMap(([, names, from]) =>
        (names ?? "").split(",").map((name) => [name.trim(), from ?? ""] as [string, string]),
      ),
    );
    const routed = [...app.matchAll(/element=\{<([A-Z][A-Za-z]+)/g)]
      .map(([, name]) => name ?? "")
      .filter((name) => name !== "Navigate" && name !== "StudioRoutes");
    const missing = [...new Set(routed)].filter((name) => {
      const from = imported.get(name);
      const file = from === undefined ? "App.tsx" : `${from.replace("./", "")}.tsx`;
      const code = readFileSync(join(SRC, file), "utf8");
      return !code.includes("usePageTitle(");
    });
    expect(missing).toEqual([]);
    expect(readFileSync(join(SRC, "studio/StudioShell.tsx"), "utf8")).toContain("usePageTitle(");
  });
});

/** A key acts within its region (part 6, D4): a document-wide key listener only where the whole page
 * is the region, the open menu's Escape and search's slash; every other key goes through
 * `ShortcutScope`. On the tree before, it found the review, tracks and requests pages. */
const DOCUMENT_KEYS = /document\.addEventListener\(\s*["']keydown["']/;
const WHOLE_PAGE = new Set(["layout/useMenu.ts", "layout/TopBar.tsx"]);

describe("keys act within their region", () => {
  it("listens for keys on the document only for the menu and search", () => {
    const found = sources(SRC, "ui")
      .filter(([path, code]) => DOCUMENT_KEYS.test(code) && !WHOLE_PAGE.has(path))
      .map(([path]) => path);
    expect(found).toEqual([]);
  });
});
