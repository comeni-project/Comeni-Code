// The figure kits as the composer knows them (part 8 spec, K5, K6): what the server serves (each
// kit's schema, starter, what it derives and its tasks' fields), and what only Studio says about a
// kit, one record keyed by component so a kit left out does not compile. The page draws a kit from
// figures/registry.ts; nothing here reaches a learner.
import { createContext, useContext } from "react";
import type { FigureKitOut } from "../../api/schema";
import type { Component } from "../../figures/schemas";
import type { Schema } from "../../figures/types";
import type { Path } from "../../yaml/document";

export type Kits = Record<string, FigureKitOut>;

/** Loaded with the composer, before it draws (ComposerPage). */
export const KitsContext = createContext<Kits>({});

export const useKits = (): Kits => useContext(KitsContext);

export const schemaOf = (kits: Kits, component: string): Schema | undefined =>
  kits[component]?.data_schema as Schema | undefined;

/** What a task is called beside Nothing, and what the learner does, in the step's words (M6FA.6). */
export interface TaskWords {
  label: string;
  says: string;
}

/** Each kit's tasks' words; a kit with none has an empty record. */
/** A figure as the server read it: its data and what it derived. */
export interface Drawn {
  data: unknown;
  derived: Record<string, unknown>;
}

/** One value a domain kit computed, in words. */
export interface Said {
  label: string;
  value: string;
}

type Data = Record<string, unknown>;
type Got = Record<string, unknown>;

const NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight"];
const many = (n: number, noun: string) => `${NUMBERS[n] ?? n} ${noun}${n === 1 ? "" : "es"}`;

function branches(at: string[]): string {
  if (at.length === 0) return "no branch";
  return `${many(at.length, "branch")} at ${at.join(", ")}`;
}

/** All Studio says and edits of one kit beside what the server serves (part 8 spec, K6). */
export interface StudioKit {
  /** Its tasks' words; a kit with none has an empty record. */
  tasks: Record<string, TaskWords>;
  /** Where its arrays of records are sheets: the form leaves these out. */
  sheets: { title: string; path: Path }[];
  /** What it computed, a line per value; null for a general kit. */
  says: ((data: Data, got: Got) => Said[]) | null;
  /** The Checks line's sentence when the lines joined would not read; null to join them. */
  headline: ((said: Said[], got: Got) => string) | null;
}

/** Every kit, so a kit left out does not compile. */
export const STUDIO_KITS: { [C in Component]: StudioKit } = {
  chart: {
    tasks: {},
    sheets: [{ title: "Values", path: ["data", "data", "values"] }],
    says: null,
    headline: null,
  },
  "compare-graphs": {
    tasks: {},
    sheets: [{ title: "Reads", path: ["data", "reads"] }],
    says: (_, got) => {
      const nodes = got.as_nodes as { nodes: string[]; edges: unknown[] };
      const edges = got.as_edges as { nodes: string[]; edges: unknown[] };
      return [
        { label: "as nodes", value: `${nodes.nodes.length} k-mers, ${nodes.edges.length} edges` },
        {
          label: "as edges",
          value: `${edges.nodes.length} (k−1)-mers, ${edges.edges.length} k-mers as edges`,
        },
      ];
    },
    headline: null,
  },
  flow: {
    tasks: {},
    sheets: [
      { title: "Nodes", path: ["data", "nodes"] },
      { title: "Edges", path: ["data", "edges"] },
      { title: "Groups", path: ["data", "groups"] },
    ],
    says: null,
    headline: null,
  },
  "graph-artifacts": {
    tasks: {
      pick: { label: "Pick a k-mer", says: "click one k-mer of a tip or a bubble" },
    },
    sheets: [{ title: "Reads", path: ["data", "reads"] }],
    says: (_, got) => {
      const support = got.support as Record<string, number>;
      const artifacts = got.artifacts as { kind: string; kmers: string[] }[];
      return [
        { label: "k-mers", value: (got.kmers as string[]).join(" ") },
        {
          label: "in one read",
          value: Object.keys(support)
            .filter((kmer) => support[kmer] === 1)
            .join(" "),
        },
        {
          label: "found",
          value:
            artifacts.length === 0
              ? "no tip or bubble"
              : artifacts.map((a) => `a ${a.kind} (${a.kmers.join(" ")})`).join(" · "),
        },
      ];
    },
    headline: null,
  },
  "kmer-graph": {
    tasks: {
      trace: { label: "Trace a path", says: "click k-mers in order, each step along an arrow" },
    },
    sheets: [{ title: "Reads", path: ["data", "reads"] }],
    says: (data, got) => {
      const kmers = got.kmers as string[];
      const said: Said[] = [
        { label: "k-mers", value: kmers.join(" ") },
        {
          label: "edges",
          value: `${(got.edges as unknown[]).length} · ${branches(got.branches as string[])}`,
        },
      ];
      if (typeof got.spells === "string") {
        const [first, last] = data.path as [number, number];
        said.push({ label: `path of ${first}–${last}`, value: `spells ${got.spells}` });
      }
      return said;
    },
    headline: (said, got) => {
      const kmers = (got.kmers as string[]).length;
      const edges = (got.edges as unknown[]).length;
      const path = said[2];
      return `${kmers} k-mers, ${edges} edges${path ? `; the ${path.label} ${path.value}` : ""}`;
    },
  },
  "kmer-window": {
    tasks: {},
    sheets: [],
    says: (data, got) => {
      const byK = got.by_k as Record<string, { count: number }>;
      const read = String(data.read);
      return Object.entries(byK).map(([k, at]) => ({
        label: `k = ${k}`,
        value: `${read.length} − ${k} + 1 = ${at.count} k-mers`,
      }));
    },
    headline: null,
  },
  "read-tiling": {
    tasks: {},
    sheets: [{ title: "Reads", path: ["data", "reads"] }],
    says: (_, got) => {
      const starts = got.starts as number[];
      const lanes = Math.max(0, ...(got.lanes as number[])) + 1;
      return [
        { label: "starts", value: starts.join(" ") },
        { label: "lanes", value: String(lanes) },
      ];
    },
    headline: null,
  },
  "sequence-track": {
    tasks: {},
    sheets: [{ title: "Features", path: ["data", "features"] }],
    says: null,
    headline: null,
  },
  table: {
    tasks: {},
    sheets: [
      { title: "Columns", path: ["data", "columns"] },
      { title: "Rows", path: ["data", "rows"] },
    ],
    says: null,
    headline: null,
  },
};
