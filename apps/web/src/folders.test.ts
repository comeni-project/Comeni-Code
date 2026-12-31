// @vitest-environment node
// The folders import downward only (part 11 spec, W4). The layers are written once, here, lowest
// first: a folder imports only folders of a lower layer, so there is no cycle between folders, and
// a new folder is placed on purpose. A folder is a top-level one, or one of studio/'s; a file at
// either root is its own. Tests and the test kit are not the app, and are left out.
import { mkdirSync, mkdtempSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, normalize, relative } from "node:path";
import { describe, expect, it } from "vitest";

const LAYERS: readonly (readonly string[])[] = [
  ["api", "styles", "ui"], // the server's words, the tokens, the shared controls
  // url, levels, words; the evidence; the needs graph; a body's blocks; and which pages Studio has
  // for whom, which the account menu asks too.
  ["common", "learner", "graph", "body", "studio/pages"],
  ["figures", "layout"],
  ["account", "node", "yaml", "health", "identity", "requests"],
  ["exam"],
  ["selftest", "placement"],
  ["route", "knowledge"],
  ["start", "explore"],
  // Studio: its pages' shared parts, then its pages, then the shell that names them.
  ["studio/WrittenElsewhere"],
  ["studio/Rail", "studio/StudioHome", "studio/Notices"],
  ["studio/StudioBar", "studio/shared", "studio/ai", "studio/land"],
  ["studio/StudioShell", "studio/editing", "studio/drafts", "studio/implementing"],
  ["studio/requests", "studio/skeletons", "studio/people", "studio/settings"],
  ["studio/drafting"],
  ["studio/composer", "studio/assistant"],
  ["studio/problem", "studio/tracks"],
  ["studio/workbench"],
  ["studio/review"],
  // The tops: only they import pages, and only a top imports a top.
  ["studio/StudioRoutes"],
  ["App"],
  ["main"],
];

const SRC = import.meta.dirname;
const NOT_APP = /\.test\.tsx?$|\.fixture\.tsx?$|\.d\.ts$|^test-setup\.ts$/;
// A named import or export, a dynamic import, and a bare one (`import "./styles"`; part 7, G1).
const IMPORT =
  /(?:import|export)\s[^'"]*?from\s+["'](\.[^"']+)["']|import\(\s*["'](\.[^"']+)["']\s*\)|import\s+["'](\.[^"']+)["']/g;

/** The folder a file is in, as the layers name it. */
function folderOf(path: string): string {
  const parts = path.split("/");
  const name = (part: string) => part.replace(/\.tsx?$/, "");
  if (parts.length === 1) return name(parts[0] as string);
  if (parts[0] === "studio") return `studio/${name(parts[1] as string)}`;
  return parts[0] as string;
}

function appFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return appFiles(path);
    return /\.tsx?$/.test(entry.name) && !NOT_APP.test(entry.name) ? [path] : [];
  });
}

/** Every import from one folder to another: [from, to, the file and what it imports]. */
function crossings(root: string, within = false): [string, string, string][] {
  const found: [string, string, string][] = [];
  for (const file of appFiles(root)) {
    const path = relative(root, file);
    for (const match of readFileSync(file, "utf8").matchAll(IMPORT)) {
      const target = normalize(join(dirname(path), (match[1] ?? match[2] ?? match[3]) as string));
      const [from, to] = [folderOf(path), target.startsWith("..") ? ".." : folderOf(target)];
      if (from !== to || within) found.push([from, to, `${path} imports ${target}`]);
    }
  }
  return found;
}

/** What breaks the layers: a folder no layer names, and an import that is not downward. */
function problems(root: string, layers = LAYERS): string[] {
  const layer = new Map(layers.flatMap((names, at) => names.map((name) => [name, at] as const)));
  const folders = new Set(appFiles(root).map((file) => folderOf(relative(root, file))));
  const unplaced = [...folders]
    .filter((name) => !layer.has(name))
    .map((name) => `${name} is in no layer`);
  const gone = [...layer.keys()]
    .filter((name) => !folders.has(name))
    .map((name) => `${name} is not a folder`);
  const upward = crossings(root)
    .filter(
      ([from, to]) =>
        layer.has(from) &&
        layer.has(to) &&
        (layer.get(to) as number) >= (layer.get(from) as number),
    )
    .map(([from, to, how]) => `${from} → ${to}, not downward: ${how}`);
  // A test's helpers never ship: no app file imports a test or a fixture (part 7, G1).
  const tested = crossings(root, true)
    .filter(([, , how]) => /\.(test|fixture)(\.tsx?)?$/.test(how))
    .map(([, , how]) => `app code imports a test's file: ${how}`);
  // App code reads nothing outside src: no test fixture, no file of the repository (part 7's review).
  const outside = crossings(root)
    .filter(([, to]) => to === "..")
    .map(([, , how]) => `app code reads outside src: ${how}`);
  return [...unplaced, ...gone, ...upward, ...tested, ...outside];
}

describe("the folders", () => {
  it("import downward only, through the one list of layers", () => {
    expect(problems(SRC)).toEqual([]);
  });

  it("are each in one layer", () => {
    const names = LAYERS.flat();
    expect(names.length).toBe(new Set(names).size);
  });

  it("see a bare import upward, and app code importing a test's file", () => {
    const root = mkdtempSync(join(tmpdir(), "folders-"));
    for (const [path, text] of [
      ["low/a.ts", 'import "../high/styles";\n'],
      ["low/b.ts", 'import { kit } from "./b.fixture";\n'],
      ["low/b.fixture.ts", "export const kit = 1;\n"],
      ["low/c.ts", 'import cases from "../../tests/fixtures/x.json";\n'],
      ["low/d.ts", 'import { kit } from "../test-kit.fixture";\n'],
      ["test-kit.fixture.ts", "export const kit = 1;\n"],
      ["high/styles.ts", "export {};\n"],
    ] as const) {
      mkdirSync(join(root, dirname(path)), { recursive: true });
      writeFileSync(join(root, path), text);
    }
    expect(problems(root, [["low"], ["high"]])).toEqual([
      "low → high, not downward: low/a.ts imports high/styles",
      "app code imports a test's file: low/b.ts imports low/b.fixture",
      "app code imports a test's file: low/d.ts imports test-kit.fixture",
      "app code reads outside src: low/c.ts imports ../tests/fixtures/x.json",
    ]);
  });

  it("name a file at a root as its own folder, and studio's folders by their name", () => {
    expect(
      ["App.tsx", "node/Body.tsx", "studio/pages.ts", "studio/editing/edits.ts"].map(folderOf),
    ).toEqual(["App", "node", "studio/pages", "studio/editing"]);
  });
});
