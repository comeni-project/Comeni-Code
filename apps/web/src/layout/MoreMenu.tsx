// What a page offers and few need each time, behind one button.
import { Link } from "react-router";
import { SECONDARY } from "./buttons";
import { useMenu } from "./useMenu";

const ITEM = "flex w-full rounded-[8px] px-3.5 py-2.5 text-left text-[14px] hover:bg-bg";

export type MenuItem = { name: string; href: string } | { name: string; onPick: () => void };

export function MoreMenu({ items }: { items: MenuItem[] }) {
  const { open, setOpen, box, button } = useMenu();
  return (
    <div ref={box} className="relative">
      <button
        ref={button}
        type="button"
        aria-label="More"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className={SECONDARY}
      >
        <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
          {[3, 8, 13].map((x) => (
            <circle key={x} cx={x} cy={8} r={1.4} className="fill-current" />
          ))}
        </svg>
      </button>
      {open && (
        <ul className="absolute top-full right-0 z-10 mt-2 flex w-52 flex-col rounded-panel border border-border bg-surface p-2 shadow-[var(--float)]">
          {items.map((item) => (
            <li key={item.name}>
              {"href" in item ? (
                <Link to={item.href} className={ITEM}>
                  {item.name}
                </Link>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    setOpen(false);
                    button.current?.focus();
                    item.onPick();
                  }}
                  className={ITEM}
                >
                  {item.name}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
