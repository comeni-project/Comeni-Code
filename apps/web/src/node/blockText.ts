// What each kind of block carries as text, for whatever reads or changes a block without caring
// which kind it is.
import type { BlockKind } from "../api/vocabulary";
import type { Block } from "./body";

const CARRIES = {
  text: "markdown",
  try: null,
  callout: "markdown",
  sequence: "letters",
  math: "tex",
  example: "markdown",
  image: "caption",
  figure: "caption",
  problem: null,
} as const satisfies Record<BlockKind, string | null>;

/** What it carries: null for one that only places something. */
export function textOf(block: Block): string | null {
  const field = CARRIES[block.kind];
  return field === null ? null : ((block as unknown as Record<string, string>)[field] ?? "");
}

export function withText<B extends Block>(block: B, text: string): B {
  const field = CARRIES[block.kind];
  return field === null ? block : { ...block, [field]: text };
}

/** Its last line ended, as every block in a body ends (#256). */
export function ended<B extends Block>(block: B): B {
  const text = textOf(block);
  return text === null || text.endsWith("\n") ? block : withText(block, `${text}\n`);
}

/** Whether nothing has been written in it yet. */
export const isEmpty = (block: Block): boolean =>
  textOf(block)?.trim() === "" && (!("title" in block) || block.title.trim() === "");
