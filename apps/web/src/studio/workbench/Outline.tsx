// The outline (S3, M4K.1): every block by kind and first words; a click opens its editor.
import type { DraftNodeOut } from "../../api/schema";
import type { Block } from "../../node/body";
import { firstWords } from "./blockKinds";

/** A text block holding only blank lines: what the format keeps between two directives so the
 * file round-trips (#372). The workbench lists it nowhere; the file still holds it. */
export const blank = (block: Block) => block.kind === "text" && block.markdown.trim() === "";

export function Outline({
  node,
  onOpen,
}: {
  node: DraftNodeOut;
  onOpen: ((at: number) => void) | null;
}) {
  return (
    <nav aria-label="Outline" className="flex flex-col gap-0.5">
      <div className="flex items-center justify-between pb-1.5">
        <span className="text-[13px] font-semibold">Outline</span>
        <span className="text-[11.5px] text-ink-3">
          {node.blocks.filter((block) => !blank(block)).length} blocks
        </span>
      </div>
      {node.blocks.map((block, at) => {
        if (blank(block)) return null;
        const inner = (
          <>
            <span className="w-[52px] flex-none font-mono text-[10.5px] text-ink-3">
              {block.kind}
            </span>
            <span className="truncate text-[12.5px]">{firstWords(block, node)}</span>
          </>
        );
        const key = `${at}:${block.kind}`;
        return onOpen === null ? (
          <div key={key} className="flex items-center gap-2 px-2 py-[5px]">
            {inner}
          </div>
        ) : (
          <button
            key={key}
            type="button"
            onClick={() => onOpen(at)}
            className="flex items-center gap-2 rounded-[7px] px-2 py-[5px] text-left hover:bg-sel-soft"
          >
            {inner}
          </button>
        );
      })}
    </nav>
  );
}
