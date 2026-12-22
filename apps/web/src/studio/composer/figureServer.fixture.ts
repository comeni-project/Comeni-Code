// The server, as far as the composer's tests need it (part 8 spec, K5): a dry run of a figure's
// edit answered by reading its YAML, as code-schema would, with what it derives taken from
// served.json (never worked out here). Missing alt text refuses the file and still draws it.
import { parse } from "yaml";
import type { CheckedOut, StudioFigureOut } from "../../api/schema";
import { derivedOf, FIGURE_KITS } from "../../figures/served.fixture";
import { type Answer, sentEdit } from "../../test-kit";

const problem = (code: string, field: string | null, message: string) => ({
  code,
  field,
  message,
  file: "figures/new.yaml",
  line: null,
  text: message,
});

/** One of the kits' own checks, standing in for the rest: a flow's edge must name its nodes. */
function flowEnds(component: string, data: unknown) {
  if (component !== "flow") return [];
  const { nodes = [], edges = [] } = data as {
    nodes?: { id: string }[];
    edges?: Record<string, string>[];
  };
  const ids = new Set(nodes.map((node) => node.id));
  return edges.flatMap((edge, at) =>
    ["from", "to"]
      .filter((end) => !ids.has(String(edge[end])))
      .map((end) => problem("CS1007", `data.edges[${at}].${end}`, `no node is ${edge[end]}`)),
  );
}

/** A dry run's answer for the text an edit sends. */
export function checkedFigure(text: string, stem = "new"): CheckedOut {
  let file: Record<string, unknown>;
  try {
    file = parse(text) as Record<string, unknown>;
  } catch {
    return {
      saves: false,
      problems: [problem("CS1023", null, "is not valid YAML")],
      warnings: [],
      figure: null,
    };
  }
  const component = String(file?.component ?? "");
  const interact = (file?.interact ?? null) as Record<string, unknown> | null;
  let derived: Record<string, unknown> = {};
  try {
    derived = derivedOf(component, file.data, interact);
  } catch (missing) {
    // Data served.json does not hold: drawn with nothing derived, as a general kit is. Said, so a
    // test that needs it knows to add it to tests/figures/served.py.
    console.warn(String(missing));
  }
  const alt = typeof file.alt === "string" ? file.alt : "";
  const problems = [
    ...(alt.trim() === ""
      ? [problem("CS1024", "alt", "has no alt text: the type, what it shows")]
      : []),
    ...flowEnds(component, file.data),
  ];
  const figure = {
    stem,
    component,
    alt,
    data: file.data,
    derived,
    source: null,
    text,
    ...(interact === null ? {} : { interact }),
  } as unknown as StudioFigureOut;
  // A refused file is still drawn while only its description is wrong (K5).
  const drawn = problems.every((p) => p.code === "CS1024");
  return { saves: problems.length === 0, problems, warnings: [], figure: drawn ? figure : null };
}

/** The answers a composer's test needs from the server besides its draft: the kits, and dry runs. */
export const FIGURE_SERVER: Record<string, Answer | ((init: RequestInit | undefined) => Answer)> = {
  "GET /api/studio/figure-kits": { body: FIGURE_KITS },
  "POST /api/studio/drafts/d-1/edits dry-run": (init) => ({
    body: checkedFigure(String(sentEdit(init).text ?? "")),
  }),
};
