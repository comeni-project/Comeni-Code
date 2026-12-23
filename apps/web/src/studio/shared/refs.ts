// Names for parts of a node and of a proposal, read and written here only (part 7 spec, E2).
// An item's ref (`block/3`, `exam/tpm-or-count`) follows code_schema/refs.py, its kinds from
// ITEM_REFS; a skeleton's score key (`need/s1/node/tpm`) follows studio/targets.py. Both are held
// to Python's by the shared cases in tests/fixtures/.
import { ITEM_REFS } from "../../api/vocabulary";

type Kinds = typeof ITEM_REFS;
type FieldOf<F> = F extends "place" ? number : string;
/** One item of a node, as code_schema names it: a block by place, a question by id. */
export type ItemRef = {
  [K in keyof Kinds]: { kind: K } & { -readonly [F in keyof Kinds[K]]: FieldOf<Kinds[K][F]> };
}[keyof Kinds];

const PLACE = /^(0|[1-9][0-9]*)$/;
const NAME = /^[^/\s]+$/;

export function readItemRef(text: string): ItemRef | null {
  const slash = text.indexOf("/");
  const kind = slash < 0 ? text : text.slice(0, slash);
  if (!Object.hasOwn(ITEM_REFS, kind)) return null;
  const fields = Object.entries(ITEM_REFS[kind as keyof Kinds]) as [string, "place" | "name"][];
  const [field] = fields;
  if (field === undefined) return slash < 0 ? ({ kind } as ItemRef) : null;
  const rest = slash < 0 ? null : text.slice(slash + 1);
  if (rest === null) return null;
  const [name, shape] = field;
  if (shape === "place")
    return PLACE.test(rest) ? ({ kind, [name]: Number(rest) } as ItemRef) : null;
  return NAME.test(rest) ? ({ kind, [name]: rest } as ItemRef) : null;
}

export function refText(ref: ItemRef): string {
  const values = Object.keys(ITEM_REFS[ref.kind]).map((name) =>
    String((ref as Record<string, unknown>)[name]),
  );
  return [ref.kind, ...values].join("/");
}

export const blockRef = (at: number): ItemRef => ({ kind: "block", at });
export const tryRef = (question: string): ItemRef => ({ kind: "try", question });
export const examRef = (question: string): ItemRef => ({ kind: "exam", question });
export const resourceRef = (at: number): ItemRef => ({ kind: "resource", at });
export const figureRef = (stem: string): ItemRef => ({ kind: "figure", stem });

/** What a skeleton's judge scores: a stub, or one of its needs (`need/s1/node/tpm`). */
export type ScoreKey =
  | { kind: "stub"; stub: string }
  | { kind: "need"; stub: string; target: string };

const NEED_TARGET = /^(node|stub)\/[^/\s]+$/;

export function readScoreKey(text: string): ScoreKey | null {
  const [kind, stub, ...rest] = text.split("/");
  if (stub === undefined || !NAME.test(stub)) return null;
  if (kind === "stub" && rest.length === 0) return { kind, stub };
  const target = rest.join("/");
  if (kind === "need" && NEED_TARGET.test(target)) return { kind, stub, target };
  return null;
}

export const scoreText = (key: ScoreKey): string =>
  key.kind === "stub" ? `stub/${key.stub}` : `need/${key.stub}/${key.target}`;

/** What a request is merged into, as a choice in a list holds it: an indexed node or a request. */
export type MergeTarget = { kind: "node" | "request"; id: string };

export const mergeText = (target: MergeTarget): string => `${target.kind}/${target.id}`;

export function readMergeTarget(text: string): MergeTarget | null {
  const [kind, id, ...rest] = text.split("/");
  if ((kind !== "node" && kind !== "request") || id === undefined || rest.length > 0) return null;
  return NAME.test(id) ? { kind, id } : null;
}
