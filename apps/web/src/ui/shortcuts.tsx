// Code's one way a key acts (part 6, D4): within a region, while focus is inside it, never while
// typing and never with a modifier, so a single-key shortcut is the region's alone (WCAG 2.1.4).
// A page names its region's keys; a part inside it adds its own with `useShortcut`.
import {
  createContext,
  type KeyboardEvent,
  type ReactNode,
  useContext,
  useEffect,
  useMemo,
  useRef,
} from "react";

type Run = () => void;
// Each key's runs, the latest registered last: a part that goes leaves the others' (the review).
type Keys = Map<string, Run[]>;

const ScopeContext = createContext<Keys | null>(null);

/** The inputs a key types into: every kind but those pressed or picked (a tick box, a button). */
const PRESSED = new Set([
  "checkbox",
  "radio",
  "button",
  "submit",
  "reset",
  "range",
  "color",
  "file",
]);

/** Whether a key goes to what is being typed: a field, a select, editable text, or a chord. */
export function typing(
  event: Pick<globalThis.KeyboardEvent, "target" | "metaKey" | "ctrlKey" | "altKey">,
) {
  if (event.metaKey || event.ctrlKey || event.altKey) return true;
  const target = event.target;
  if (!(target instanceof Element)) return false;
  if (target.closest("textarea, select") !== null) return true;
  const input = target.closest("input");
  if (input !== null && !PRESSED.has(input.type)) return true;
  const editable = target.closest("[contenteditable]");
  return editable !== null && editable.getAttribute("contenteditable") !== "false";
}

/** A region whose keys act while focus is inside it. It can take focus itself, so a click on its
 * empty space puts the keyboard in it. */
export function ShortcutScope({
  label,
  keys = {},
  className,
  children,
}: {
  label: string;
  keys?: Record<string, Run>;
  className?: string | undefined;
  children: ReactNode;
}) {
  const added = useMemo<Keys>(() => new Map(), []);
  const own = useRef(keys);
  own.current = keys;
  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (typing(event)) return;
    const run = own.current[event.key] ?? added.get(event.key)?.at(-1);
    if (run === undefined) return;
    event.preventDefault();
    run();
  }
  return (
    <ScopeContext value={added}>
      {/* biome-ignore lint/a11y/useSemanticElements: a group of controls with keys, not a fieldset */}
      <div
        role="group"
        aria-label={label}
        tabIndex={-1}
        onKeyDown={onKeyDown}
        className={className}
      >
        {children}
      </div>
    </ScopeContext>
  );
}

/** One more key for the region this is in, running the latest `run`. */
export function useShortcut(key: string, run: Run) {
  const scope = useContext(ScopeContext);
  const latest = useRef(run);
  latest.current = run;
  useEffect(() => {
    if (scope === null) return;
    const call = () => latest.current();
    scope.set(key, [...(scope.get(key) ?? []), call]);
    return () => {
      const left = (scope.get(key) ?? []).filter((each) => each !== call);
      if (left.length > 0) scope.set(key, left);
      else scope.delete(key);
    };
  }, [scope, key]);
}
