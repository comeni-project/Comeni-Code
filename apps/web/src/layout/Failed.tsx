// What a page that asks questions shows when it cannot get the next one: why, and two ways on.
import { useEffect, useRef } from "react";
import { Link } from "react-router";
import { SECONDARY } from "./buttons";
import { ErrorNotice } from "./ErrorNotice";

/** What takes a question's place takes its focus too, so it is heard and the keyboard is not lost. */
export function useFocusHere<T extends HTMLElement>() {
  const here = useRef<T>(null);
  useEffect(() => here.current?.focus(), []);
  return here;
}

export function Failed({
  error,
  out,
  onRetry,
}: {
  error: Error;
  out: string;
  onRetry: () => void;
}) {
  const here = useFocusHere<HTMLDivElement>();
  return (
    <div className="flex flex-col gap-5">
      <div ref={here} role="alert" tabIndex={-1} className="outline-none">
        <ErrorNotice error={error} />
      </div>
      <div className="flex items-center gap-3">
        <button type="button" className={SECONDARY} onClick={onRetry}>
          Try again
        </button>
        <Link to={out} className={SECONDARY}>
          Go to your route
        </Link>
      </div>
    </div>
  );
}
