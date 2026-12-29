// A page's name in the tab, and where focus goes when the page changes (part 6, D2).
import { useEffect, useRef } from "react";
import { useLocation } from "react-router";

const PRODUCT = "Comeni Code";

/** Names the page in the tab's title: `name · Comeni Code`, or the product alone for none. */
export function usePageTitle(name: string | null | undefined) {
  useEffect(() => {
    document.title = name ? `${name} · ${PRODUCT}` : PRODUCT;
  }, [name]);
}

/** Mounted once in the app: on a new path (not the first load), focus goes to the page's heading,
 * or to its main region while it has none, so a screen reader hears the page change and the
 * keyboard starts at its top. */
export function FocusOnNavigate() {
  const { pathname } = useLocation();
  const shown = useRef(pathname);
  useEffect(() => {
    if (shown.current === pathname) return; // the first load, or no new page
    shown.current = pathname;
    // After the new page has drawn: its heading may come with its data, so look once it paints.
    const frame = requestAnimationFrame(() => {
      const target =
        document.querySelector<HTMLElement>("main h1, h1") ?? document.querySelector("main");
      if (target === null) return;
      if (!target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
      target.focus({ preventScroll: false });
    });
    return () => cancelAnimationFrame(frame);
  }, [pathname]);
  return null;
}
