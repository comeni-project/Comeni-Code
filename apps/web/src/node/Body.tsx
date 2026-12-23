// A node's blocks in the identity, each where the author put it (M3P5.5, M4.1.2). How a kind is
// drawn is its line in DRAWN; images and figures are numbered in one sequence (M6IM.5, M6FG.6).

import type { ReactNode } from "react";
import type { Components } from "react-markdown";
import type { TryQuestion as Asked, FigureOut } from "../api/schema";
import type { BlockKind } from "../api/vocabulary";
import { type Block, headingsOf } from "../body/body";
import { Formula } from "../body/Formula";
import { componentsFor, Prose, SectionNumbers } from "../body/prose";
import { Figure } from "../figures/Figure";
import type { Event } from "../learner/log";
import { Callout } from "./Callout";
import { Example } from "./Example";
import { Picture, type Pictures } from "./Picture";
import { type NamedCallout, Problem, type ProblemLive, type ProblemShown } from "./Problem";
import { SequenceBlock } from "./SequenceBlock";
import { TryQuestion } from "./TryQuestion";

type Of<K extends BlockKind> = Extract<Block, { kind: K }>;

/** The page around a block: what it may need besides itself. */
interface Page {
  big: boolean;
  components: Components;
  questions: Map<string, Asked>;
  figures: FigureOut[];
  drawn: Map<string, FigureOut>;
  pictures: Pictures | undefined;
  /** The first callout of each title, which a problem's mistake may name. */
  named: Map<string, NamedCallout>;
  problem: { shown: ProblemShown; live?: ProblemLive } | undefined;
  onEvent: ((event: Event) => void) | undefined;
}

/** Where it sits: its place in the body, and its place among those its kind is counted with. */
interface Place {
  index: number;
  number: number;
}

const DRAWN: { [K in BlockKind]: (block: Of<K>, page: Page, place: Place) => ReactNode } = {
  text: (block, page) =>
    block.markdown.trim() === "" ? null : (
      <Prose markdown={block.markdown} components={page.components} />
    ),
  callout: (block, page, { index }) => (
    <Callout
      anchor={page.named.get(block.title)?.block === block ? `callout-${index}` : undefined}
      kind={block.callout}
      title={block.title}
      markdown={block.markdown}
      components={page.components}
    />
  ),
  sequence: (block) => <SequenceBlock letters={block.letters} />,
  // In its own panel, left-aligned, as the Node board draws a formal definition (#344).
  math: (block) => (
    <div
      data-block="math"
      className="rounded-xl border border-border bg-surface px-5 py-4 text-[17px] [&_.katex-display]:my-0 [&_.katex-display]:text-left [&_.katex-display>.katex]:text-left"
    >
      <Formula tex={block.tex} display />
    </div>
  ),
  example: (block, page) => (
    <Example title={block.title} markdown={block.markdown} components={page.components} />
  ),
  image: (block, page, { number }) => {
    const record = recordOf(block, page);
    return page.pictures === undefined || record === undefined ? null : (
      <Picture
        record={record}
        src={page.pictures.url(block.file)}
        caption={block.caption}
        number={number}
        components={page.components}
      />
    );
  },
  figure: (block, page, { number }) => (
    <Figure
      record={page.drawn.get(block.file)}
      stem={block.file}
      caption={block.caption}
      number={number}
      components={page.components}
    />
  ),
  try: (block, page, { number }) => {
    const question = page.questions.get(block.question);
    return question === undefined ? null : (
      <TryQuestion
        question={question}
        number={number}
        big={page.big}
        figure={question.figure ? page.drawn.get(question.figure) : undefined}
        figures={page.figures}
        onEvent={page.onEvent}
      />
    );
  },
  problem: (_, page) =>
    page.problem === undefined ? null : (
      <Problem
        problem={page.problem.shown}
        live={page.problem.live}
        named={page.named}
        onEvent={page.onEvent}
      />
    ),
};

const recordOf = (block: Of<"image">, page: Page) =>
  page.pictures?.records.find((record) => record.file === block.file);

/** What a block is numbered among, or null: only what the page draws is counted. */
function countedWith(block: Block, page: Page): "figure" | "question" | null {
  if (block.kind === "figure") return "figure";
  // Never drawn without its credit.
  if (block.kind === "image") return recordOf(block, page) === undefined ? null : "figure";
  if (block.kind === "try") return page.questions.has(block.question) ? "question" : null;
  return null;
}

/** A key says what it keys, so the third block cannot collide with a question named 2. */
function keyOf(block: Block, index: number): string {
  if (block.kind === "try") return `try:${block.question}`;
  if (block.kind === "problem") return "problem";
  return `${block.kind}:${"file" in block ? `${block.file}:` : ""}${index}`;
}

export function Body({
  blocks,
  questions,
  big = false,
  pictures,
  figures = [],
  problem,
  onEvent,
}: {
  blocks: Block[];
  questions: Asked[];
  big?: boolean;
  /** The node's image records and where each file is served; numbered when on a page. */
  pictures?: Pictures | undefined;
  /** The node's figures, which figure blocks and try questions name by stem (M6FG.6). */
  figures?: FigureOut[];
  /** The node's problem, drawn at its block; `live` only on a learner's page (M6LP.5). */
  problem?: { shown: ProblemShown; live?: ProblemLive } | undefined;
  /** Each answer and reveal, for the evidence log (M8.2 D1); a learner's page passes it. */
  onEvent?: ((event: Event) => void) | undefined;
}) {
  const named = new Map<string, NamedCallout>();
  for (const [index, block] of blocks.entries()) {
    if (block.kind === "callout" && !named.has(block.title)) {
      named.set(block.title, { block, anchor: `callout-${index}` });
    }
  }
  const page: Page = {
    big,
    components: componentsFor(big),
    questions: new Map(questions.map((question) => [question.id, question])),
    figures,
    drawn: new Map(figures.map((figure) => [figure.stem, figure])),
    pictures,
    named,
    problem,
    onEvent,
  };
  // First steps numbers its sections.
  const numbers = new Map(big ? headingsOf(blocks).map(({ id }, at) => [id, at + 1]) : []);
  const counted = { figure: 0, question: 0 };
  const placed = blocks.map((block, index) => {
    const among = countedWith(block, page);
    if (among !== null) counted[among] += 1;
    return { block, index, number: among === null ? 0 : counted[among] };
  });
  return (
    <SectionNumbers.Provider value={numbers}>
      {placed.map(({ block, index, number }) => (
        <Drawn key={keyOf(block, index)} block={block} page={page} index={index} number={number} />
      ))}
    </SectionNumbers.Provider>
  );
}

function Drawn({ block, page, index, number }: { block: Block; page: Page } & Place) {
  // The table is keyed by kind, which TypeScript cannot follow through a union.
  const draw = DRAWN[block.kind] as
    | ((block: Block, page: Page, place: Place) => ReactNode)
    | undefined;
  return draw === undefined ? null : draw(block, page, { index, number });
}
