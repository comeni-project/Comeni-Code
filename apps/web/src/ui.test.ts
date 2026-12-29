// @vitest-environment node
// One of each control, and one needs walk (part 11 spec, W6). By source, over the app outside
// ui/ (where the controls are) and graph/ (where the walk is); tests and fixtures are not read.
// Each exception is named here, with why.
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";
import { pageAt } from "./studio/pages";

const SRC = import.meta.dirname;
const NOT_APP = /\.test\.tsx?$|\.fixture\.tsx?$|\.d\.ts$|^test-kit\.tsx$|^test-setup\.ts$/;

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

/** The lines of `text` a pattern matches: a comment above one exempts nothing (part 7, G1). */
function unmarked(text: string, pattern: RegExp): number[] {
  return text.split("\n").flatMap((line, at) => (pattern.test(line) ? [at + 1] : []));
}

const TAB = /role=\{?["'`]tab(list)?["'`]/;
const SEGMENTED = /aria-pressed|role=\{?["'`]radiogroup["'`]|type=\{?["'`]radio["'`]/;

/** The controls a page draws itself rather than through ui/, each file with how many and why: a
 * table the guard holds, so a new one is a change to the guard a reviewer sees, never a comment
 * anyone can write (part 7, G1). */
const OWN_CONTROLS: Record<string, readonly [number, string]> = {
  "node/answering.tsx": [1, "an answer's options"],
  "node/TryQuestion.tsx": [1, "an answer's options"],
  "start/StartPage.tsx": [1, "a list of goals to pick from"],
  "studio/workbench/AnswerEditor.tsx": [1, "which option is right"],
  "studio/review/VerdictPanel.tsx": [1, "a verdict, each with its words"],
  "studio/composer/Choose.tsx": [1, "a list of figures to pick from"],
  "studio/composer/Interaction.tsx": [1, "what a learner does with a figure, each with its words"],
  "studio/drafting/ProposalView.tsx": [1, "which of two texts to keep, each shown whole"],
  "studio/tracks/TracksPage.tsx": [1, "a list of texts to pick from"],
  "studio/assistant/AssistantPage.tsx": [1, "a list of chats to pick from"],
  "figures/domain/parts.tsx": [1, "a figure's parts, each toggled on its own"],
  "explore/ExplorePage.tsx": [1, "the level filter's cards, each with its count"],
  "placement/LevelChoice.tsx": [2, "choice cards, each with its words"],
  "selftest/TestStart.tsx": [2, "choice cards for the kinds of question"],
};

/** Hand-made controls in these files: each found as `path: what`. */
function controlsOf(files: [string, string, string][]): string[] {
  const found: string[] = [];
  for (const [path, code, written] of files) {
    if (TAB.test(code)) found.push(`${path}: a tab bar of its own`);
    const lines = unmarked(written, SEGMENTED);
    const allowed = OWN_CONTROLS[path]?.[0];
    if (allowed === undefined)
      for (const line of lines) found.push(`${path}:${line}: a segmented control of its own`);
    else if (lines.length > allowed)
      found.push(
        `${path}: draws ${lines.length} segmented controls of its own; OWN_CONTROLS allows ${allowed}`,
      );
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

const controls = (root: string): string[] => controlsOf(sources(root, "ui"));

const NEEDS = /needed_by|\.needs\b|\bneeds\s*[,}]|\.neededBy\(/;

/** Whether the expression goes on past the line break at `at`: its next line starts with an operator. */
function goesOn(code: string, at: number): boolean {
  return /^\s*([?:.&|+*/-]|\?\?)/.test(code.slice(at + 1, at + 200));
}

/** The body that starts at `from`: braces balanced, or an expression up to its statement's end. */
function bodyAt(code: string, from: number): string {
  let at = from;
  while (/\s/.test(code[at] ?? "")) at += 1;
  let depth = 0;
  for (let end = at; end < code.length; end += 1) {
    const char = code[end];
    if (char === "{" || char === "(" || char === "[") depth += 1;
    else if (char === "}" || char === ")" || char === "]") {
      depth -= 1;
      if (depth === 0 && code[at] === "{") return code.slice(at, end + 1);
      if (depth < 0) return code.slice(at, end);
    } else if (
      depth === 0 &&
      code[at] !== "{" &&
      (char === ";" || (char === "\n" && !goesOn(code, end)))
    )
      return code.slice(at, end);
  }
  return code.slice(at);
}

/** Functions that call themselves where the needs are read: a walk by recursion (part 7, G1). */
function recursiveOverNeeds(code: string): string[] {
  // A function declaration, a function or arrow assigned to a name, and a method (part 7's review).
  const named = code.matchAll(
    /function\s+(\w+)\s*\([^)]*\)[^{]*|(?:const|let)\s+(\w+)\s*=\s*(?:function\b\s*\w*\s*\([^)]*\)[^{]*|(?:\([^)]*\)|\w+)(?:\s*:\s*[^=]+)?\s*=>)|^\s*(?:async\s+)?(?!if\b|for\b|while\b|switch\b|catch\b|return\b)(\w+)\s*\([^)]*\)\s*(?::\s*[^{=]+)?(?=\{)/gm,
  );
  return [...named].flatMap((found) => {
    const name = found[1] ?? found[2] ?? found[3] ?? "";
    const body = bodyAt(code, (found.index ?? 0) + found[0].length);
    // A method calls itself through `this`; a function by its bare name, not as another's member.
    const self = found[3] ? `\\bthis\\.${name}\\(` : `(?<![\\w.])${name}\\(`;
    return NEEDS.test(body) && new RegExp(self).test(body) ? [name] : [];
  });
}

/** Walks over the needs outside the one graph: each found as `path: what`. */
function walks(root: string): string[] {
  const found: string[] = [];
  for (const [path, code] of sources(root, "graph")) {
    if (READERS.has(path) || !NEEDS.test(code)) continue;
    if (/\.(pop|shift)\(\)/.test(code)) found.push(`${path}: keeps a walk's stack or queue`);
    for (const name of recursiveOverNeeds(code))
      found.push(`${path}: walks by calling ${name} again`);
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
    // A comment no longer exempts: only OWN_CONTROLS does.
    expect(unmarked('<input\n  // own control: an answer\n  type="radio"\n/>', SEGMENTED)).toEqual([
      3,
    ]);
    expect(NEEDS.test("const { needs } = topic")).toBe(true);
    expect(NEEDS.test("graph.neededBy(id)")).toBe(true);
    const recursive = "function deep(id) {\n  return topic.needs.map((need) => deep(need));\n}";
    expect(recursiveOverNeeds(recursive)).toEqual(["deep"]);
    expect(
      recursiveOverNeeds(
        "const up = (id) => (byId[id].needs.length ? up(byId[id].needs[0]) : id);",
      ),
    ).toEqual(["up"]);
    // Part 7's review: a function expression, a method, and an arrow body over several lines.
    expect(
      recursiveOverNeeds(
        "const deep = function (id) {\n  return topic.needs.map(deep);\n  deep(id);\n};",
      ),
    ).toEqual(["deep"]);
    expect(
      recursiveOverNeeds(
        "class Walk {\n  down(id) {\n    for (const n of g.needs) this.down(n);\n  }\n}",
      ),
    ).toEqual(["down"]);
    expect(
      recursiveOverNeeds(
        "const up = (id) =>\n  byId[id].needs.length\n    ? up(byId[id].needs[0])\n    : id;",
      ),
    ).toEqual(["up"]);
  });
});

describe("an exempt file is held to its count", () => {
  it("finds a second control drawn in a file OWN_CONTROLS allows one", () => {
    const radio = '<input type="radio" />';
    expect(controlsOf([["start/StartPage.tsx", radio, radio]])).toEqual([]);
    expect(controlsOf([["start/StartPage.tsx", radio, `${radio}\n${radio}`]])).toEqual([
      "start/StartPage.tsx: draws 2 segmented controls of its own; OWN_CONTROLS allows 1",
    ]);
  });
});

describe("one of each control", () => {
  it("draws tabs, segmented controls and fields only through ui/", () => {
    expect(controls(SRC)).toEqual([]);
  });

  it("counts in OWN_CONTROLS exactly what each file still draws", () => {
    const stale = Object.entries(OWN_CONTROLS).filter(([path, [count]]) => {
      const found = sources(SRC, "ui").find(([at]) => at === path);
      return found === undefined || unmarked(found[2], SEGMENTED).length !== count;
    });
    expect(stale).toEqual([]);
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

/** Every page a router names sets its title (part 6, D2): each routed component calls
 * `usePageTitle` in its own function, resolved through its file's imports or found in the router's
 * own file; a name that cannot be resolved fails, never passes (the review). Studio's shell names
 * each Studio page from STUDIO_PAGES, so each Studio route needs an entry there. */
function untitled(routerFile: string, read: (path: string) => string): string[] {
  const router = read(routerFile);
  const imported = new Map<string, string>();
  for (const [, names, from] of router.matchAll(/import\s*\{([^}]+)\}\s*from\s*"(\.[^"]+)"/g)) {
    for (const name of (names ?? "").split(",")) {
      const [real, alias] = name.trim().split(/\s+as\s+/);
      if (real) imported.set((alias ?? real).trim(), (from ?? "").replace(/^\.\//, ""));
    }
  }
  const routed = [...router.matchAll(/element=\{<([A-Z][A-Za-z]+)/g)]
    .map(([, name]) => name ?? "")
    .filter((name) => !["Navigate", "StudioRoutes", "Suspense"].includes(name));
  const missing: string[] = [];
  for (const name of new Set(routed)) {
    const from = imported.get(name);
    const file = from === undefined ? routerFile : `${from}.tsx`;
    let code: string;
    try {
      code = read(file);
    } catch {
      missing.push(`${name}: cannot be read at ${file}`);
      continue;
    }
    const start = code.search(new RegExp(`function ${name}\\(`));
    if (start < 0) {
      missing.push(`${name}: not found in ${file}`);
      continue;
    }
    const rest = code.slice(start + 1);
    const next = rest.search(/\n(export )?(default )?function /);
    const body = next < 0 ? rest : rest.slice(0, next);
    if (!/^\s*usePageTitle\(/m.test(body)) missing.push(`${name}: no usePageTitle in ${file}`);
  }
  return missing;
}

describe("every page has a title", () => {
  const read = (path: string) => readFileSync(join(SRC, path), "utf8");

  it("calls usePageTitle in each page App.tsx routes to, and in Studio's shell", () => {
    expect(untitled("App.tsx", read)).toEqual([]);
    expect(read("studio/StudioShell.tsx")).toMatch(/^\s*usePageTitle\(/m);
  });

  it("has an entry in STUDIO_PAGES for each Studio route, which names it", () => {
    const routes = [...read("studio/StudioRoutes.tsx").matchAll(/path="([a-z-]+)/g)].map(
      ([, path]) => `/studio/${path}`,
    );
    expect(routes.filter((path) => pageAt(path) === undefined)).toEqual([]);
  });

  it("fails on a page it cannot resolve, or whose own function has no title", () => {
    const files: Record<string, string> = {
      "Router.tsx": [
        'import { Gone } from "./gone/Gone";',
        'import {\n  Shared,\n} from "./shared/Pages";',
        "const routes = <><Route element={<Gone />} /><Route element={<Shared />} />",
        "<Route element={<Local />} /></>;",
        "function Local() { return null; }",
      ].join("\n"),
      "shared/Pages.tsx": [
        'export function Other() {\n  usePageTitle("Other");\n}',
        "export function Shared() {\n  return null; // usePageTitle( in a comment\n}",
      ].join("\n"),
    };
    const read = (path: string) => {
      const found = files[path];
      if (found === undefined) throw new Error(path);
      return found;
    };
    expect(untitled("Router.tsx", read)).toEqual([
      "Gone: cannot be read at gone/Gone.tsx",
      "Shared: no usePageTitle in shared/Pages.tsx",
      "Local: no usePageTitle in Router.tsx",
    ]);
  });
});

/** A key acts within its region (part 6, D4): a document-wide key listener only where the whole page
 * is the region, the open menu's Escape and search's slash; every other key goes through
 * `ShortcutScope`. On the tree before, it found the review, tracks and requests pages. */
const PAGE_KEYS =
  /(document|window)\.addEventListener\(\s*["']key(down|up|press)["']|\b(document|window)\.onkey(down|up|press)\s*=/;
const WHOLE_PAGE = new Set(["layout/useMenu.ts", "layout/TopBar.tsx"]);

describe("keys act within their region", () => {
  it("listens for keys on the page only for the menu and search", () => {
    // Every folder, ui/ too (it was left out before).
    const found = sources(SRC, "none")
      .filter(([path, code]) => PAGE_KEYS.test(code) && !WHOLE_PAGE.has(path))
      .map(([path]) => path);
    expect(found).toEqual([]);
  });

  it("sees a page listener however it is written", () => {
    for (const line of [
      'document.addEventListener("keydown", f)',
      "window.addEventListener('keyup', f)",
      "window.onkeydown = f",
      'document.addEventListener(\n  "keypress", f)',
    ])
      expect(PAGE_KEYS.test(line), line).toBe(true);
  });
});
