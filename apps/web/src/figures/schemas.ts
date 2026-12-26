// Generated from packages/code-figures/src/code_figures/schemas/ and readings.json by
// `npm run figure-types`.
// Do not edit (M6.4 spec, M6FG.2).
export const TWO_READINGS = [
  {
    "name": "a YAML 1.1 boolean",
    "pattern": "^(yes|Yes|YES|no|No|NO|on|On|ON|off|Off|OFF)$"
  },
  {
    "name": "a number only YAML 1.2 reads",
    "pattern": "^(?![-+]?(0|[1-9][0-9]*)(\\.[0-9]*([eE][-+][0-9]+)?)?$)([-+]?[0-9]+|0o[0-7]+|0x[0-9a-fA-F]+|[-+]?(\\.[0-9]+|[0-9]+(\\.[0-9]*)?)([eE][-+]?[0-9]+)?|[-+]?\\.(inf|Inf|INF)|\\.(nan|NaN|NAN))$"
  },
  {
    "name": "a merge key",
    "pattern": "^<<$"
  },
  {
    "name": "a value key",
    "pattern": "^=$"
  }
] as const;

export const CHARACTERS = {
  "name": "a tab, a line separator or a control character",
  "pattern": "[\\u0000-\\u0009\\u000b\\u000c\\u000e-\\u001f\\u007f-\\u009f\\u2028\\u2029\\ufffe\\uffff]"
} as const;

export type Component = "chart" | "compare-graphs" | "flow" | "graph-artifacts" | "kmer-graph" | "kmer-window" | "read-tiling" | "sequence-track" | "table";

export interface FigureData {
  "chart": ChartData;
  "compare-graphs": CompareGraphsData;
  "flow": FlowData;
  "graph-artifacts": GraphArtifactsData;
  "kmer-graph": KmerGraphData;
  "kmer-window": KmerWindowData;
  "read-tiling": ReadTilingData;
  "sequence-track": SequenceTrackData;
  "table": TableData;
}

export type Mark =
  | ("bar" | "line" | "point" | "area" | "rule" | "tick" | "text")
  | {
      type: MarkType;
      point?: boolean;
      interpolate?: "linear" | "monotone" | "step";
      opacity?: number;
    };
export type MarkType = "bar" | "line" | "point" | "area" | "rule" | "tick" | "text";
export type Cell = string | number | boolean | null;

export interface ChartData {
  mark?: Mark;
  data: {
    /**
     * @maxItems 2000
     */
    values: {
      [k: string]: Cell;
    }[];
  };
  encoding?: Encoding;
  /**
   * @minItems 1
   * @maxItems 4
   */
  layer?: [
    {
      mark: Mark;
      encoding?: Encoding;
    },
    ...{
      mark: Mark;
      encoding?: Encoding;
    }[],
  ];
}
export interface Encoding {
  x?: Channel;
  y?: Channel;
  x2?: Channel;
  y2?: Channel;
  xOffset?: Channel;
  color?: Channel;
  size?: Channel;
  shape?: Channel;
  opacity?: Channel;
  text?: Channel;
  detail?: Channel;
  row?: Channel;
  column?: Channel;
}
export interface Channel {
  field?: string;
  type: "quantitative" | "ordinal" | "nominal" | "temporal";
  aggregate?: "count" | "sum" | "mean" | "median" | "min" | "max";
  bin?:
    | boolean
    | {
        maxbins?: number;
      };
  timeUnit?:
    "year" | "month" | "date" | "day" | "hours" | "yearmonth" | "yearmonthdate" | "monthdate";
  sort?: ("ascending" | "descending") | null | (string | number)[];
  stack?: ("zero" | "normalize" | "center") | null | boolean;
  title?: string;
  scale?: {
    zero?: boolean;
    /**
     * @maxItems 50
     */
    domain?: (string | number)[];
    type?: "linear" | "log" | "sqrt";
  };
  axis?: {
    title?: string;
    format?: string;
    tickCount?: number;
  } | null;
  legend?: {
    title?: string;
  } | null;
}

export interface CompareGraphsData {
  /**
   * @minItems 1
   * @maxItems 8
   */
  reads: [
    {
      sequence: string;
    },
    ...{
      sequence: string;
    }[],
  ];
  k: number;
}

export interface FlowData {
  /**
   * @minItems 1
   * @maxItems 20
   */
  nodes: [
    {
      id: string;
      label: string;
      group?: string;
    },
    ...{
      id: string;
      label: string;
      group?: string;
    }[],
  ];
  /**
   * @maxItems 40
   */
  edges: {
    from: string;
    to: string;
    label?: string;
  }[];
  direction?: "right" | "down";
  /**
   * @maxItems 4
   */
  groups?: {
    id: string;
    label: string;
  }[];
}

export interface GraphArtifactsData {
  /**
   * @minItems 1
   * @maxItems 8
   */
  reads: [
    {
      sequence: string;
    },
    ...{
      sequence: string;
    }[],
  ];
  k: number;
  marks?: "shown" | "hidden";
}

export interface KmerGraphData {
  /**
   * @minItems 1
   * @maxItems 8
   */
  reads: [
    {
      sequence: string;
      note?: string;
    },
    ...{
      sequence: string;
      note?: string;
    }[],
  ];
  k: number;
  highlight: "none" | "branches" | "path";
  /**
   * @minItems 2
   * @maxItems 2
   */
  path?: [number, number, ...number[]];
  spell?: "shown" | "hidden";
}

export interface KmerWindowData {
  read: string;
  k: number;
  /**
   * @minItems 2
   * @maxItems 2
   */
  range: [number, number, ...number[]];
}

export interface ReadTilingData {
  genome: string;
  /**
   * @minItems 1
   * @maxItems 8
   */
  reads: [
    {
      sequence: string;
    },
    ...{
      sequence: string;
    }[],
  ];
}

export interface SequenceTrackData {
  alphabet: "dna" | "rna" | "protein";
  sequence?: string;
  length?: number;
  /**
   * @maxItems 30
   */
  features: {
    start: number;
    end: number;
    label: string;
    kind: "exon" | "intron" | "cds" | "utr" | "primer" | "motif" | "region";
    strand?: "+" | "-";
  }[];
}

export interface TableData {
  /**
   * @minItems 1
   * @maxItems 8
   */
  columns: [
    {
      name: string;
      type: "text" | "number" | "sequence";
      unit?: string;
      decimals?: number;
    },
    ...{
      name: string;
      type: "text" | "number" | "sequence";
      unit?: string;
      decimals?: number;
    }[],
  ];
  /**
   * @maxItems 50
   */
  rows: (string | number | null)[][];
}
