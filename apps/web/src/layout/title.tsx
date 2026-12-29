// A page's name in the tab, and where focus goes when the page changes (part 6, D2).
import { useEffect, useRef } from "react";
import { NavigationType, useLocation, useNavigationType } from "react-router";

const PRODUCT = "Comeni Code";

/** The names asked for now, by whoever asked: the deepest wins, so a page inside a shell names
 * itself over the shell's name for it, and the shell's comes back once the page goes. */
const ASKED = new Map<symbol, { name: string | null | undefined; depth: number }>();

function shown() {
  let best: { name: string | null | undefined; depth: number } | undefined;
  for (const asked of ASKED.values())
    if (best === undefined || asked.depth >= best.depth) best = asked;
  document.title = best?.name ? `${best.name} · ${PRODUCT}` : PRODUCT;
}

/** Names the page in the tab's title: `name · Comeni Code`, or the product alone for none.
 * `depth`: how far inside another named page this one is (a draft inside Studio's shell is 1). */
export function usePageTitle(name: string | null | undefined, depth = 0) {
  const me = useRef(Symbol("title"));
  useEffect(() => {
    const key = me.current;
    ASKED.set(key, { name, depth });
    shown();
    return () => {
      ASKED.delete(key);
      shown();
    };
  }, [name, depth]);
}

/** How long a new page may take to draw its heading, with its data, before focus settles on its
 * main region instead. */
const WAIT_MS = 1000;

const heading = () =>
  document.querySelector<HTMLElement>("main h1") ?? document.querySelector<HTMLElement>("h1");

function focus(target: HTMLElement) {
  if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
  target.focus();
}

/** Mounted once in the app: on a new path the user went to (not the first load, not a redirect,
 * not a change of query), focus goes to the page's heading, waiting a little for one that comes
 * with its data, or to its main region when none comes; never away from where the page itself
 * put focus. A screen reader hears the page change, and the keyboard starts at its top. */
export function FocusOnNavigate() {
  const { pathname } = useLocation();
  const how = useNavigationType();
  const shown = useRef(pathname);
  useEffect(() => {
    if (shown.current === pathname) return; // the first load, or the same page
    shown.current = pathname;
    if (how === NavigationType.Replace) return; // a redirect: part of where the user was going
    let settled = false;
    // Whether the new page put focus inside itself: then it is the page's. Focus left on a link
    // that stays (the top bar, Studio's rail) is not.
    const placed = () => {
      const active = document.activeElement;
      const main = document.querySelector("main");
      return active !== null && active !== heading() && main?.contains(active);
    };
    const settle = () => {
      if (settled) return;
      if (placed()) {
        settled = true;
        return;
      }
      const found = heading();
      if (found !== null) {
        settled = true;
        focus(found);
      }
    };
    settle();
    const watch = new MutationObserver(settle);
    watch.observe(document.body, { childList: true, subtree: true });
    const giveUp = setTimeout(() => {
      watch.disconnect();
      const main = document.querySelector<HTMLElement>("main");
      if (!settled && !placed() && main !== null) focus(main);
      settled = true;
    }, WAIT_MS);
    return () => {
      watch.disconnect();
      clearTimeout(giveUp);
    };
  }, [pathname, how]);
  return null;
}
