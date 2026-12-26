// @vitest-environment node
// One of each control, and one needs walk (part 11 spec, W6). By source, over the app outside
// ui/ (where the controls are) and graph/ (where the walk is); tests and fixtures are not read.
// Each exception is named here, with why.
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = import.meta.dirname;
const NOT_APP = /\.test\.tsx?$|\.fixture\.tsx?$|\.d\.ts$|^test-kit\.tsx$|^test-setup\.ts$/;

/** Radios and pressed buttons that are not a segmented control: each is a control of its own. */
const OWN_KIND: Record<string, string> = {
  "node/TryQuestion.tsx": "an answer's options",
  "node/TestQuestion.tsx": "an answer's options",
  "placement/LevelChoice.tsx": "choice cards, each with its words",
  "selftest/TestStart.tsx": "choice cards for the kinds of question",
  "start/StartPage.tsx": "a list of goals to pick from",
  "studio/assistant/AssistantPage.tsx": "a list of chats to pick from",
  "studio/tracks/TracksPage.tsx": "a list of tracks to pick from",
  "studio/composer/Choose.tsx": "a list of figures to pick from",
  "explore/ExplorePage.tsx": "filters that toggle each on its own, and the level filter's cards",
  "figures/domain/parts.tsx": "a figure's parts, each toggled on its own",
  "studio/review/VerdictPanel.tsx": "a verdict, each with its words",
  "studio/composer/Interaction.tsx": "what a learner does with a figure, each with its words",
  "studio/drafting/DraftAI.tsx": "which of two texts to keep, each shown whole",
  "studio/workbench/AnswerEditor.tsx": "which option is right",
};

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

/** The app's files outside a folder, by path from src, as code: comments taken out. */
function sources(root: string, outside: string): [string, string][] {
  return appFiles(root)
    .map((file) => [relative(root, file), readFileSync(file, "utf8")] as [string, string])
    .filter(([path]) => !path.startsWith(`${outside}/`))
    .map(([path, text]) => [
      path,
      text.replace(/\/\*[\s\S]*?\*\//g, "").replace(/(^|[^:])\/\/.*$/gm, "$1"),
    ]);
}

/** Hand-made controls: each found as `path: what`. */
function controls(root: string): string[] {
  const found: string[] = [];
  for (const [path, code] of sources(root, "ui")) {
    if (/role="tab(list)?"/.test(code)) found.push(`${path}: a tab bar of its own`);
    if (/aria-pressed|role="radiogroup"|type="radio"/.test(code) && !(path in OWN_KIND))
      found.push(`${path}: a segmented control of its own`);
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

/** Walks over the needs outside the one graph: each found as `path: what`. */
function walks(root: string): string[] {
  const found: string[] = [];
  for (const [path, code] of sources(root, "graph")) {
    if (READERS.has(path) || !/needed_by|\.needs\b/.test(code)) continue;
    if (/\.pop\(\)/.test(code)) found.push(`${path}: keeps a walk's stack`);
    for (const statement of code.split(/;|\n\s*\n/)) {
      if (
        /needed_by|\.needs\b/.test(statement) &&
        /new (Map|Set)\b|\.push\(|\.add\(/.test(statement)
      ) {
        found.push(`${path}: fills a collection from the needs`);
        break;
      }
    }
  }
  return found;
}

describe("one of each control", () => {
  it("draws tabs, segmented controls and fields only through ui/", () => {
    expect(controls(SRC)).toEqual([]);
  });

  it("names each exception that is still a file", () => {
    const paths = new Set(appFiles(SRC).map((file) => relative(SRC, file)));
    expect([...Object.keys(OWN_KIND), ...READERS].filter((path) => !paths.has(path))).toEqual([]);
  });
});

describe("one walk", () => {
  it("walks the needs only in graph/RouteGraph", () => {
    expect(walks(SRC)).toEqual([]);
  });
});
