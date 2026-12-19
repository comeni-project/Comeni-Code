// What a page offers and few need each time, behind one button.
import { Link } from "react-router";
import { SECONDARY } from "./buttons";
import { useMenu } from "./useMenu";

export function MoreMenu({ links }: { links: { name: string; href: string }[] }) {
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
          {links.map(({ name, href }) => (
            <li key={name}>
              <Link to={href} className="flex rounded-[8px] px-3.5 py-2.5 text-[14px] hover:bg-bg">
                {name}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
