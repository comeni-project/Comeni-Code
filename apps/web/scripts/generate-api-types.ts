// npm run api-types: regenerate src/api/schema.ts from apps/api/openapi.json (M0 part 7 spec, P7.2).
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { compile, type JSONSchema } from "json-schema-to-typescript";

export const OPENAPI_JSON = fileURLToPath(new URL("../../api/openapi.json", import.meta.url));
export const API_TYPES = fileURLToPath(new URL("../src/api/schema.ts", import.meta.url));
export const VOCABULARY = fileURLToPath(new URL("../src/api/vocabulary.ts", import.meta.url));

type Json = null | boolean | number | string | Json[] | { [key: string]: Json };

// Pydantic gives every property a title; json-schema-to-typescript would turn each into a type
// alias (DurationMs, Status1, …). Refs move from the OpenAPI location to $defs.
//
// `title` is that keyword everywhere except inside `properties`, where it is the name of a field.
// Dropping it there too lost NodeOut.title, StopOut.title and ResultOut.title (M3 part 3).
function prepare(value: Json, naming = false): Json {
  if (Array.isArray(value)) return value.map((entry) => prepare(entry));
  if (value === null || typeof value !== "object") return value;
  return Object.fromEntries(
    Object.entries(naming ? value : tagged(value))
      .filter(([key]) => naming || key !== "title")
      .map(([key, v]) => [
        key,
        key === "$ref" && typeof v === "string"
          ? v.replace("#/components/schemas/", "#/$defs/")
          : prepare(v, key === "properties"),
      ]),
  );
}

/** A tag (`kind: "text"`) is always sent and always asked for, though Pydantic, which has a default
 * for it, calls it optional. */
function tagged(schema: { [key: string]: Json }): { [key: string]: Json } {
  const { properties, required } = schema;
  if (properties === null || typeof properties !== "object" || Array.isArray(properties))
    return schema;
  const tags = Object.entries(properties)
    .filter(([, of]) => of !== null && typeof of === "object" && "const" in of)
    .map(([name]) => name);
  if (tags.length === 0) return schema;
  const asked = Array.isArray(required) ? required : [];
  return { ...schema, required: [...new Set([...asked, ...tags])] };
}

export async function renderApiTypes(openapi: {
  components: { schemas: Record<string, Json> };
}): Promise<string> {
  const defs = prepare(openapi.components.schemas) as Record<string, Json>;
  const names = Object.keys(defs);
  const root = {
    type: "object",
    additionalProperties: false,
    required: names,
    properties: Object.fromEntries(names.map((name) => [name, { $ref: `#/$defs/${name}` }])),
    $defs: defs,
  } as JSONSchema;
  const body = await compile(root, "ApiSchemas", {
    bannerComment: "",
    additionalProperties: false,
    style: { printWidth: 100, trailingComma: "all" },
  });
  return `// Generated from apps/api/openapi.json by \`npm run api-types\`. Do not edit (M0 part 7 spec, P7.2).\n${body}`;
}

export const readOpenApi = () => JSON.parse(readFileSync(OPENAPI_JSON, "utf8"));

interface Vocabulary {
  lists: Record<string, { type: string; words: string[] }>;
  labels: Record<string, { type: string; words: Record<string, string> }>;
  limits: Record<string, unknown>;
  blockText: Record<string, string | null>;
  itemRefs: Record<string, Record<string, "place" | "name">>;
}

/** The lists and limits Python holds, as constants (code_api/vocabulary.py). */
export function renderVocabulary(openapi: { "x-vocabulary": Vocabulary }): string {
  const { lists, labels, limits, blockText, itemRefs } = openapi["x-vocabulary"];
  // A list's type is a schema's name, or one of its fields (`WorkItemOut["stage"]`).
  const types = [
    ...new Set([...Object.values(lists), ...Object.values(labels)].map((of) => of.type)),
  ]
    .map((type) => type.split("[")[0] ?? type)
    .filter((type) => type !== "string");
  const constants = Object.entries(lists).map(
    ([name, { type, words }]) =>
      `export const ${name} = ${JSON.stringify(words)} as const satisfies readonly ${type}[];`,
  );
  const labelled = Object.entries(labels).map(
    ([name, { type, words }]) =>
      `export const ${name} = ${JSON.stringify(words)} as const satisfies Record<${type}, string>;`,
  );
  return [
    "// Generated from apps/api/openapi.json by `npm run api-types`. Do not edit.",
    // A block's kinds are its classes' tags: no schema lists them apart.
    `import type { ${[...new Set([...types.filter((type) => type !== "BlockKind"), "NodeOut"])].sort().join(", ")} } from "./schema";`,
    "",
    'export type BlockKind = NodeOut["blocks"][number]["kind"];',
    "",
    ...constants,
    "/** Each state's one label (states and writers spec, S4). */",
    ...labelled,
    `export const LIMITS = ${JSON.stringify(limits)} as const;`,
    "/** The field each kind of block carries its text in; null for one that only places something. */",
    `export const BLOCK_TEXT = ${JSON.stringify(blockText)} as const satisfies Record<BlockKind, string | null>;`,
    "/** Each kind of item a ref names (`block/3`): its fields, a place in a list or a name. */",
    `export const ITEM_REFS = ${JSON.stringify(itemRefs)} as const;`,
    "",
  ].join("\n");
}

if (import.meta.url === `file://${process.argv[1]}`) {
  writeFileSync(API_TYPES, await renderApiTypes(readOpenApi()));
  writeFileSync(VOCABULARY, renderVocabulary(readOpenApi()));
  console.log("wrote src/api/schema.ts and vocabulary.ts");
}
