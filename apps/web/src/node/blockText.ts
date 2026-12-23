// What each kind of block carries as text, for whatever reads or changes a block without caring
// which kind it is.
import { BLOCK_TEXT } from "../api/vocabulary";
import type { Block } from "../body/body";

/** What it carries: null for one that only places something. */
export function textOf(block: Block): string | null {
  const field = BLOCK_TEXT[block.kind];
  return field === null ? null : ((block as unknown as Record<string, string>)[field] ?? "");
}

export function withText<B extends Block>(block: B, text: string): B {
  const field = BLOCK_TEXT[block.kind];
  return field === null ? block : { ...block, [field]: text };
}

/** The last line ended, as every block's text in a body ends (#256). */
export const endLine = (text: string) => (text.endsWith("\n") ? text : `${text}\n`);

/** Its last line ended, as every block in a body ends (#256). */
export function ended<B extends Block>(block: B): B {
  const text = textOf(block);
  return text === null ? block : withText(block, endLine(text));
}

/** Whether nothing has been written in it yet. */
export const isEmpty = (block: Block): boolean =>
  textOf(block)?.trim() === "" && (!("title" in block) || block.title.trim() === "");
