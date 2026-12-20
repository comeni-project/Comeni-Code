// Markdown in the identity, shared by the body's text, its callouts and examples (M3P5.5, M4.1.2),
// with `$…$` formulas drawn by KaTeX (M6.2 spec, M6MX.1).
//
// react-markdown renders to React elements and skips raw HTML, so nothing an author writes
// reaches the page as markup (invariant 6). The page's title is the only h1: a `#` in a body is
// drawn as a section heading.
import { createContext, memo, type ReactNode, useContext } from "react";
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import { slugOf } from "./body";
import { Formula } from "./Formula";

function textOf(children: ReactNode): string {
  if (typeof children === "string" || typeof children === "number") return String(children);
  if (Array.isArray(children)) return children.map(textOf).join("");
  if (children !== null && typeof children === "object" && "props" in children) {
    return textOf((children.props as { children?: ReactNode }).children);
  }
  return "";
}

/** The number each section of a First steps page carries, by its id, as its own board draws it:
 * "1 · The instructions are inside". Empty on every other page. */
export const SectionNumbers = createContext<ReadonlyMap<string, number>>(new Map());

function Section({ big, children }: { big: boolean; children?: ReactNode }) {
  const id = slugOf(textOf(children));
  const number = useContext(SectionNumbers).get(id);
  return (
    <h2
      id={id}
      className={`scroll-mt-20 font-semibold tracking-[-0.01em] text-ink ${
        big ? "mt-3 text-[30px]" : "mt-2.5 text-[23px]"
      }`}
    >
      {number === undefined ? "" : `${number} · `}
      {children}
    </h2>
  );
}

const made = (big: boolean): Components => {
  const heading = ({ children }: { children?: ReactNode }) => (
    <Section big={big}>{children}</Section>
  );
  return {
    h1: heading,
    h2: heading,
    h3: ({ children }) => <h3 className="text-[18px] font-semibold text-ink">{children}</h3>,
    p: ({ children }) => (
      <p className={`leading-[1.65] text-ink-2 ${big ? "text-[20px]" : "text-[15px]"}`}>
        {children}
      </p>
    ),
    strong: ({ children }) => <strong className="font-semibold text-ink">{children}</strong>,
    a: ({ href, children }) => {
      const outside = href?.startsWith("http") ?? false;
      return (
        <a
          href={href}
          className="text-sel hover:text-ink"
          {...(outside ? { target: "_blank", rel: "noopener noreferrer" } : {})}
        >
          {children}
        </a>
      );
    },
    ul: ({ children }) => (
      <ul className="flex list-disc flex-col gap-1.5 pl-5 text-[15px] leading-[1.65] text-ink-2">
        {children}
      </ul>
    ),
    ol: ({ children }) => (
      <ol className="flex list-decimal flex-col gap-1.5 pl-5 text-[15px] leading-[1.65] text-ink-2">
        {children}
      </ol>
    ),
    // remark-math marks `$$…$$` on its own lines as display math inside a pre: drawn bare.
    pre: ({ children, node }) => {
      const inner = node?.children[0];
      const classes = inner?.type === "element" ? inner.properties.className : undefined;
      if (Array.isArray(classes) && classes.includes("math-display")) return <>{children}</>;
      return (
        <pre className="overflow-x-auto rounded-[9px] border border-border bg-bg px-3.5 py-3 font-mono text-[13px] leading-[1.7] text-ink">
          {children}
        </pre>
      );
    },
    code: ({ children, className }) => {
      // Formulas are what remark-math found, as code-schema finds them (M6MX.1).
      if (className?.includes("math-inline"))
        return <Formula tex={String(children)} display={false} />;
      if (className?.includes("math-display")) return <Formula tex={String(children)} display />;
      return (
        <code
          className={
            className === undefined
              ? "rounded-[5px] border border-border bg-surface px-1 py-px font-mono text-[0.9em] text-ink [pre_&]:border-0 [pre_&]:bg-transparent [pre_&]:p-0 [pre_&]:text-[1em]"
              : "font-mono"
          }
        >
          {children}
        </code>
      );
    },
    blockquote: ({ children }) => (
      <blockquote className="border-border-2 border-l-2 pl-4 text-ink-2">{children}</blockquote>
    ),
  };
};

// Made once: components made while drawing are new ones each time, and React would take every
// paragraph and formula out of the page and put it back.
const PLAIN = made(false);
const BIG = made(true);

export const componentsFor = (big: boolean): Components => (big ? BIG : PLAIN);

const PLUGINS = [remarkGfm, remarkMath];

export const Prose = memo(function Prose({
  markdown,
  components,
}: {
  markdown: string;
  components: Components;
}) {
  return (
    <Markdown skipHtml remarkPlugins={PLUGINS} components={components}>
      {markdown}
    </Markdown>
  );
});
