// Code's one tab bar (part 11 spec, W2): a tablist whose tabs move focus with the arrow keys and are
// chosen with Enter or Space, so a page that asks before changing tab is asked only when a tab is
// chosen. It reports the choice; whether that is a URL or a state is the page's.
import { type KeyboardEvent, type ReactNode, useRef } from "react";

export type TabsLook = "page" | "panel" | "pill";

const LOOKS: Record<TabsLook, { list: string; tab: string; on: string; off: string }> = {
  page: {
    list: "flex gap-0.5 border-b border-border",
    tab: "flex items-center gap-[7px] px-3.5 py-[9px] text-[13.5px]",
    on: "font-semibold text-ink shadow-[inset_0_-2px_0_var(--ink)]",
    off: "text-ink-2",
  },
  panel: {
    list: "flex border-b border-border",
    tab: "flex items-center gap-1.5 px-3.5 py-2.5 text-[13px]",
    on: "font-semibold text-ink shadow-[inset_0_-2px_0_var(--ink)]",
    off: "text-ink-2",
  },
  pill: {
    list: "flex gap-1",
    tab: "rounded-[7px] px-3 py-1 text-[12.5px]",
    on: "bg-bg font-semibold text-ink",
    off: "text-ink-2",
  },
};

// An id may hold no space (aria-controls is a list of ids), and a key may ("All open").
const slug = (key: string) => key.replace(/[^A-Za-z0-9_-]+/g, "-");
export const tabId = (id: string, key: string) => `${id}-tab-${slug(key)}`;
export const panelId = (id: string, key: string) => `${id}-panel-${slug(key)}`;

export function Tabs<T extends string>({
  id,
  label,
  look,
  tabs,
  value,
  onSelect,
  className = "",
}: {
  id: string;
  label: string;
  look: TabsLook;
  tabs: readonly { key: T; label: ReactNode }[];
  value: T;
  onSelect: (key: T) => void;
  className?: string;
}) {
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const style = LOOKS[look];
  const focus = (at: number) => buttons.current[(at + tabs.length) % tabs.length]?.focus();
  const onKeyDown = (event: KeyboardEvent, at: number) => {
    const moves: Record<string, number> = {
      ArrowRight: at + 1,
      ArrowLeft: at - 1,
      Home: 0,
      End: tabs.length - 1,
    };
    const to = moves[event.key];
    if (to === undefined) return;
    event.preventDefault();
    focus(to);
  };
  return (
    <div role="tablist" aria-label={label} className={`${style.list} ${className}`.trim()}>
      {tabs.map((tab, at) => {
        const on = tab.key === value;
        return (
          <button
            key={tab.key}
            ref={(made) => {
              buttons.current[at] = made;
            }}
            id={tabId(id, tab.key)}
            type="button"
            role="tab"
            aria-selected={on}
            aria-controls={on ? panelId(id, tab.key) : undefined}
            tabIndex={on ? 0 : -1}
            onClick={() => onSelect(tab.key)}
            onKeyDown={(event) => onKeyDown(event, at)}
            className={`${style.tab} ${on ? style.on : style.off}`}
          >
            {tab.label}
          </button>
        );
      })}
    </div>
  );
}

/** The panel a tab shows, named by it. */
export function TabPanel({
  tabsId,
  tab,
  className,
  children,
}: {
  tabsId: string;
  tab: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      role="tabpanel"
      id={panelId(tabsId, tab)}
      aria-labelledby={tabId(tabsId, tab)}
      className={className}
    >
      {children}
    </div>
  );
}
