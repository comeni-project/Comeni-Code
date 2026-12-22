// npm run figure-types: regenerate src/figures/schemas.ts from code-figures' schemas (M6.4 spec,
// M6FG.2). The schemas are the one statement of what a figure's data may hold. The browser checks
// nothing against them (part 8 spec, K5: the server checks); it takes its types from them, and the
// YAML writer the forms the two readers read apart.
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { compile, type JSONSchema } from "json-schema-to-typescript";

export const SCHEMA_FOLDER = fileURLToPath(
  new URL("../../../packages/code-figures/src/code_figures/schemas/", import.meta.url),
);
export const READINGS = fileURLToPath(
  new URL("../../../packages/code-figures/src/code_figures/readings.json", import.meta.url),
);
export const FIGURE_TYPES = fileURLToPath(new URL("../src/figures/schemas.ts", import.meta.url));

const typeName = (component: string) =>
  `${component
    .split("-")
    .map((part) => part[0]?.toUpperCase() + part.slice(1))
    .join("")}Data`;

export function readSchemas(): Record<string, JSONSchema> {
  const names = readdirSync(SCHEMA_FOLDER)
    .filter((name) => name.endsWith(".json"))
    .sort();
  return Object.fromEntries(
    names.map((name) => [
      name.replace(/\.json$/, ""),
      JSON.parse(readFileSync(`${SCHEMA_FOLDER}${name}`, "utf8")),
    ]),
  );
}

/** The plain YAML forms the server and the browser read apart (M6.5 spec, M6CO.3). */
export function readReadings(): { name: string; pattern: string }[] {
  return JSON.parse(readFileSync(READINGS, "utf8")).forms;
}

/** The raw characters the two readers read apart, refused anywhere in a file (#392). */
export function readCharacters(): { name: string; pattern: string } {
  return JSON.parse(readFileSync(READINGS, "utf8")).characters;
}

export async function renderFigureTypes(
  schemas: Record<string, JSONSchema>,
  readings = readReadings(),
  characters = readCharacters(),
): Promise<string> {
  const types: string[] = [];
  for (const [component, schema] of Object.entries(schemas)) {
    const { $comment: _comment, ...plain } = schema as JSONSchema & { $comment?: string };
    types.push(
      await compile(plain as JSONSchema, typeName(component), {
        bannerComment: "",
        additionalProperties: false,
        // A bound is checked by the schema; as a type it is just a list (no tuple per length).
        maxItems: -1,
        style: { printWidth: 100, trailingComma: "all" },
      }),
    );
  }
  const map = Object.keys(schemas)
    .map((component) => `  "${component}": ${typeName(component)};`)
    .join("\n");
  return [
    "// Generated from packages/code-figures/src/code_figures/schemas/ and readings.json by",
    "// `npm run figure-types`.",
    "// Do not edit (M6.4 spec, M6FG.2).",
    `export const TWO_READINGS = ${JSON.stringify(readings, null, 2)} as const;`,
    "",
    `export const CHARACTERS = ${JSON.stringify(characters, null, 2)} as const;`,
    "",
    `export type Component = ${Object.keys(schemas)
      .map((component) => JSON.stringify(component))
      .join(" | ")};`,
    "",
    `export interface FigureData {\n${map}\n}`,
    "",
    ...types,
  ].join("\n");
}

if (import.meta.url === `file://${process.argv[1]}`) {
  writeFileSync(FIGURE_TYPES, await renderFigureTypes(readSchemas()));
  console.log("wrote src/figures/schemas.ts");
}
