// The page and card every account screen is drawn in, as on the L14 and L15 boards (M4S.6).

import type { ReactNode } from "react";
import { useEffect, useRef } from "react";
import { Link } from "react-router";
import { TopBar } from "../layout/TopBar";

export function AuthPage({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen">
      <TopBar />
      <main className="flex flex-wrap items-start justify-center gap-14 px-4 pt-14 pb-16">
        {children}
        <p className="w-full text-center text-[13.5px] text-ink-3">
          <Link to="/privacy" className="underline">
            Privacy
          </Link>
        </p>
      </main>
    </div>
  );
}

interface CardProps {
  title: string;
  lead?: ReactNode;
  tag?: ReactNode;
  children?: ReactNode;
}

export function AuthCard({ title, lead, tag, children }: CardProps) {
  return (
    <section className="flex w-full max-w-[420px] flex-col gap-[18px] rounded-panel border border-border bg-surface p-8">
      {tag}
      <div className="flex flex-col gap-1.5">
        <h1 className="text-[26px] font-semibold tracking-[-0.02em]">{title}</h1>
        {lead !== undefined && <p className="text-[14px] leading-relaxed text-ink-2">{lead}</p>}
      </div>
      {children}
    </section>
  );
}

/** The sentences about the whole form, in the colour that means "needs you". */
/** A form's own errors, said aloud as they appear (D1). Given the form's whole refusal
 * (`refused`), each new one also takes focus to the first control it marks invalid. */
export function FormErrors({
  errors = [],
  refused,
  id,
}: {
  errors?: readonly string[] | undefined;
  refused?: object | undefined;
  /** For a control outside a field (the age box) to be described by these errors. */
  id?: string | undefined;
}) {
  const here = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (refused === undefined || Object.keys(refused).length === 0) return;
    // The page's first refused control, in its order: a box before the form, then the form's.
    const page = here.current?.closest("main") ?? here.current?.closest("form");
    page?.querySelector<HTMLElement>("[aria-invalid='true']")?.focus();
  }, [refused]);
  return (
    <div ref={here} id={id} role="alert" className="contents">
      {errors.map((error) => (
        <p
          key={error}
          className="rounded-control bg-open-soft px-3.5 py-2.5 text-[13.5px] text-open"
        >
          {error}
        </p>
      ))}
    </div>
  );
}
