// The figure kits as the composer knows them (part 8 spec, K5, K6): what the server serves (each
// kit's schema, starter, what it derives and its tasks' fields), and what only Studio says about a
// kit, keyed by component so a kit left out does not compile. The page draws a kit from
// figures/registry.ts; nothing here reaches a learner.
import { createContext, useContext } from "react";
import type { FigureKitOut } from "../../api/schema";
import type { Component } from "../../figures/schemas";
import type { Schema } from "../../figures/types";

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
export const TASK_WORDS: Record<Component, Record<string, TaskWords>> = {
  chart: {},
  "compare-graphs": {},
  flow: {},
  "graph-artifacts": {
    pick: { label: "Pick a k-mer", says: "click one k-mer of a tip or a bubble" },
  },
  "kmer-graph": {
    trace: { label: "Trace a path", says: "click k-mers in order, each step along an arrow" },
  },
  "kmer-window": {},
  "read-tiling": {},
  "sequence-track": {},
  table: {},
};
