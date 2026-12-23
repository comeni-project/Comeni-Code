// The top bar every page shares: the transit-line mark, search (W6.1, M3 part 3 spec), and the
// account cell (M4.8a spec, M4S.1), beside whatever a page puts there.
import { type ReactNode, useEffect, useRef } from "react";
import { Link, useNavigate } from "react-router";
import { Field, TextInput } from "../ui/Field";
import { AccountButton } from "./AccountButton";
import { Mark } from "./Mark";

export const Glass = () => (
  <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden="true" className="shrink-0">
    <circle cx="7" cy="7" r="5" className="fill-none stroke-current" strokeWidth={1.6} />
    <path d="M11 11l3.5 3.5" className="stroke-current" strokeWidth={1.6} strokeLinecap="round" />
  </svg>
);

export const SEARCH_LABEL = "Search topics, tools and goals";

/** The board's shortcut: `/` puts the cursor in the field, unless a field already has it. */
export function useSlashFocuses(field: React.RefObject<HTMLInputElement | null>) {
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key !== "/" || event.metaKey || event.ctrlKey || event.altKey) return;
      const active = document.activeElement;
      const typing =
        active instanceof HTMLInputElement ||
        active instanceof HTMLTextAreaElement ||
        (active instanceof HTMLElement && active.isContentEditable);
      const here = field.current;
      // No field, or one hidden on a phone: the key is the browser's.
      if (typing || here === null || here.checkVisibility?.() === false) return;
      event.preventDefault();
      here.focus();
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [field]);
}

/** A page with a search of its own asks the bar for none (`search={false}`). */
export function TopBar({ children, search = true }: { children?: ReactNode; search?: boolean }) {
  const field = useRef<HTMLInputElement>(null);
  const navigate = useNavigate();
  useSlashFocuses(field);

  function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const words = field.current?.value.trim() ?? "";
    if (words === "") return;
    navigate(`/?${new URLSearchParams({ q: words })}`);
  }

  return (
    <header className="grid h-15 grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-3 border-b border-border bg-bg px-4 sm:gap-6 sm:px-7 md:grid-cols-[1fr_minmax(0,460px)_1fr]">
      <Mark />

      {search ? (
        <search className="flex min-w-0 items-center justify-end">
          {/* There is no room for a field on a phone: Start has the same one (#551). */}
          <Link
            to="/start"
            aria-label="Search"
            className="flex size-[38px] shrink-0 items-center justify-center rounded-control border border-border-2 bg-surface text-ink-2 sm:hidden"
          >
            <Glass />
          </Link>
          <form onSubmit={onSubmit} className="hidden w-full sm:block">
            <Field
              label={SEARCH_LABEL}
              labelClassName="sr-only"
              className="flex h-[38px] w-full items-center gap-2.5 rounded-control border border-border-2 bg-surface px-3.5 text-ink-3 focus-within:border-sel"
            >
              <Glass />
              <TextInput
                ref={field}
                type="search"
                name="q"
                placeholder={SEARCH_LABEL}
                className="w-full bg-transparent text-[14px] text-ink outline-none placeholder:text-ink-3"
              />
              <kbd className="rounded-[5px] border border-border px-1.5 py-px font-mono text-[11px] text-ink-3">
                /
              </kbd>
            </Field>
          </form>
        </search>
      ) : (
        <span />
      )}

      <div className="flex items-center justify-end gap-3">
        {children}
        <AccountButton />
      </div>
    </header>
  );
}
