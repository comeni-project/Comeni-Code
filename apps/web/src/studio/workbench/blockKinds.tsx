// What Studio does with each kind of block: its line in KINDS says how it is added, named, edited and
// deleted. A kind left out does not compile. How a page draws it is node/Body.tsx's table.
import type { ReactNode } from "react";
import { FormField } from "../../account/FormField";
import type { DraftNodeOut } from "../../api/schema";
import type { BlockKind } from "../../api/vocabulary";
import type { Block } from "../../body/body";
import { deleteBlock, type Edit, removeFigure, removeImage } from "../editing/edits";
import { MarkdownField } from "../editing/MarkdownField";
import { CalloutFields } from "./CalloutFields";
import { LettersField } from "./LettersField";
import { MathField } from "./MathField";

type Of<K extends BlockKind> = Extract<Block, { kind: K }>;

interface Kind<B extends Block> {
  /** The add button's name; null for a kind the workbench does not add. */
  add: string | null;
  /** The same in an exam question's stem; null where a stem does not take one. */
  addToStem: string | null;
  /** A new one, with nothing in it; null where it is made elsewhere, with what it places. */
  blank: B | null;
  /** What it is called in lists; "" when nothing is written yet. */
  name: (block: B, node: DraftNodeOut) => string;
  /** Where it is made and edited: in its place, in the composer, a page of its own (M6CO.1), or in a
   * tab, the block only placing what is built there (M6PB.1). */
  opens: "here" | "composer" | "tab";
  /** Its fields; null where its editor is another. */
  fields: ((block: B, onChange: (block: B) => void, label?: string) => ReactNode) | null;
  /** What deleting it asks, and does. */
  deleting: string;
  remove: (block: B) => (at: number) => Edit;
}

const firstLine = (text: string) => text.trim().split("\n")[0] ?? "";
const PLAIN = { opens: "here", deleting: "Delete this block?", remove: () => deleteBlock } as const;

const KINDS: { [K in BlockKind]: Kind<Of<K>> } = {
  text: {
    ...PLAIN,
    add: "Add a text block",
    addToStem: "Add a text block to the stem",
    blank: { kind: "text", markdown: "" },
    name: (block) => firstLine(block.markdown.replace(/[#*_`>[\]]/g, "")),
    fields: (block, onChange, label) => (
      <MarkdownField
        {...(label === undefined ? {} : { label })}
        value={block.markdown}
        onChange={(markdown) => onChange({ ...block, markdown })}
      />
    ),
  },
  try: {
    opens: "here",
    add: "Add a try block",
    addToStem: null,
    blank: null, // made with its question (question.ts)
    name: (block, node) =>
      node.questions.find((q) => q.id === block.question)?.ask ?? block.question,
    fields: null, // its question's editor (TryEditor)
    deleting: "Delete this block and its question?",
    remove: () => deleteBlock,
  },
  callout: {
    ...PLAIN,
    add: "Add a callout",
    addToStem: null,
    blank: { kind: "callout", callout: "misconception", title: "", markdown: "" },
    name: (block) => block.title,
    fields: (block, onChange) => <CalloutFields block={block} onChange={onChange} />,
  },
  sequence: {
    ...PLAIN,
    add: null,
    addToStem: "Add a sequence to the stem",
    blank: { kind: "sequence", letters: "" },
    name: (block) => {
      const letters = block.letters.replace(/\s+/g, "");
      return letters.length > 10 ? `${letters.slice(0, 10)}…` : letters;
    },
    fields: (block, onChange, label) => (
      <LettersField
        {...(label === undefined ? {} : { label })}
        value={block.letters}
        onChange={(letters) => onChange({ ...block, letters })}
      />
    ),
  },
  math: {
    ...PLAIN,
    add: "Add a math block",
    addToStem: "Add a math block to the stem",
    blank: { kind: "math", tex: "" },
    name: (block) => firstLine(block.tex),
    fields: (block, onChange, label) => (
      <MathField
        {...(label === undefined ? {} : { label })}
        value={block.tex}
        onChange={(tex) => onChange({ ...block, tex })}
      />
    ),
  },
  example: {
    ...PLAIN,
    add: "Add an example",
    addToStem: null,
    blank: { kind: "example", title: "", markdown: "" },
    name: (block) => block.title,
    fields: (block, onChange) => (
      <>
        <FormField
          label="Title"
          value={block.title}
          onChange={(title) => onChange({ ...block, title })}
        />
        <MarkdownField
          value={block.markdown}
          onChange={(markdown) => onChange({ ...block, markdown })}
        />
      </>
    ),
  },
  image: {
    opens: "here",
    add: "Add an image",
    addToStem: null,
    blank: { kind: "image", file: "", caption: "" },
    name: (block) => block.file,
    fields: captionField,
    // It goes whole: its block, its record and its file (M6IM.3).
    deleting: "Delete this image, its record and its file?",
    remove: (block) => () => removeImage(block.file),
  },
  figure: {
    opens: "composer",
    add: "Add a figure",
    addToStem: null,
    blank: null,
    name: (block) => block.file,
    fields: captionField,
    // Its file and every block placing it (M6FG.5).
    deleting: "Delete this figure, its file and every place it is shown?",
    remove: (block) => () => removeFigure(block.file),
  },
  problem: {
    ...PLAIN,
    opens: "tab",
    add: null,
    addToStem: null,
    blank: null,
    name: (_, node) => node.problem?.title ?? "the problem",
    fields: null,
  },
};

function captionField<B extends Of<"image"> | Of<"figure">>(
  block: B,
  onChange: (block: B) => void,
  label?: string,
): ReactNode {
  return (
    <MarkdownField
      label={label === undefined ? "Caption" : `${label} caption`}
      value={block.caption}
      onChange={(caption) => onChange({ ...block, caption })}
    />
  );
}

/** A block's own line: keyed by its kind, which TypeScript cannot follow through a union. */
export const kindOf = (block: Block) => KINDS[block.kind] as unknown as Kind<Block>;

export const firstWords = (block: Block, node: DraftNodeOut): string =>
  kindOf(block).name(block, node) || "(empty)";

const all = Object.entries(KINDS) as [BlockKind, Kind<Block>][];
// In the order the adders show them, what is not listed last.
export const ADDS = all.flatMap(([kind, { add, opens }]) =>
  add === null ? [] : [{ kind, label: add, opens }],
);
export const STEM_ADDS = all.flatMap(([kind, { addToStem, blank }]) =>
  addToStem === null || blank === null ? [] : [{ kind, label: addToStem, blank }],
);
export const blankOf = (kind: BlockKind): Block | null => KINDS[kind].blank;
