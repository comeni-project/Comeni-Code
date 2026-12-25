// What the server serves of figures, for tests (part 8 spec, K6): tests/fixtures/figures/
// served.json, written from code-figures by tests/figures/served.py and held current by pytest.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { FigureKitOut, FigureOut } from "../api/schema";
import type { Component, FigureData } from "./schemas";
import type { Schema } from "./types";

/** One of the server's findings on a figure's data (code-figures' Finding). */
export interface Finding {
  code: string;
  path: string;
  message: string;
}

interface Drawn {
  component: string;
  data: unknown;
  interact: unknown;
  derived: Record<string, unknown>;
  findings: Finding[];
}

const SERVED: { kits: FigureKitOut[]; answers: FigureOut[]; drawn: Drawn[] } = JSON.parse(
  readFileSync(resolve(process.cwd(), "../../tests/fixtures/figures/served.json"), "utf8"),
);

/** GET /api/studio/figure-kits, as the server answers it. */
export const FIGURE_KITS: FigureKitOut[] = SERVED.kits;

/** Each kit by its name. */
export const KIT: Record<string, FigureKitOut> = Object.fromEntries(
  SERVED.kits.map((kit) => [kit.name, kit]),
);

/** A figure that asks a question, or an option drawn as a graph, as a page receives it. */
export const answer = (stem: string): FigureOut => {
  const found = SERVED.answers.find((figure) => figure.stem === stem);
  if (found === undefined) throw new Error(`served.json has no ${stem}`);
  return found;
};

/** Canonical JSON: keys sorted, so data reads the same whatever order a test wrote it in. */
const canonical = (value: unknown): string =>
  JSON.stringify(value, (_, v) =>
    v !== null && typeof v === "object" && !Array.isArray(v)
      ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => a.localeCompare(b)))
      : v,
  );

/** What the server makes of `data`: what it derives and what it finds, a kit's starter's or one
 * of served.json's `drawn`. A case missing there is added to tests/figures/served.py, never worked
 * out here. */
export function servedFor(
  component: string,
  data: unknown,
  interact: unknown = null,
): { derived: Record<string, unknown>; findings: Finding[] } {
  const kit = KIT[component];
  if (kit !== undefined && interact === null && canonical(kit.starter) === canonical(data)) {
    return { derived: kit.derived, findings: [] };
  }
  const found = SERVED.drawn.find(
    (drawn) =>
      drawn.component === component &&
      canonical(drawn.data) === canonical(data) &&
      canonical(drawn.interact) === canonical(interact),
  );
  if (found === undefined) {
    throw new Error(
      `served.json has no ${component} ${canonical(data)} ${canonical(interact)}: add it to tests/figures/served.py`,
    );
  }
  return { derived: found.derived, findings: found.findings };
}

/** What the server derives from `data` (servedFor's). */
export const derivedOf = (
  component: string,
  data: unknown,
  interact: unknown = null,
): Record<string, unknown> => servedFor(component, data, interact).derived;

/** Each kit's starter, typed as its data. */
export const STARTERS = Object.fromEntries(
  SERVED.kits.map((kit) => [kit.name, kit.starter]),
) as unknown as FigureData;

/** Each kit's data schema, as the composer is served it. */
export const SCHEMA = Object.fromEntries(
  SERVED.kits.map((kit) => [kit.name, kit.data_schema as Schema]),
) as Record<Component, Schema>;

export const schemaOf = (component: string): Schema | undefined => SCHEMA[component as Component];

/** A kit's starter as the server read it: its data and what it derived. */
export const startedFigure = (component: Component) => ({
  data: STARTERS[component] as unknown,
  derived: KIT[component]?.derived ?? {},
});
