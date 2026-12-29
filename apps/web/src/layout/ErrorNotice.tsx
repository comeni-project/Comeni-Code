// A failed question to the API, said in words in the one colour that means "needs you" (W10), and
// said aloud as it appears (role="alert"; part 6, D1).
import type { Ref } from "react";
import { sentenceOf } from "../api/client";

/** `ref`, with `tabIndex={-1}`: a page that puts it in a question's place gives it focus. */
export function ErrorNotice({
  error,
  ref,
  tabIndex,
}: {
  error: Error;
  ref?: Ref<HTMLParagraphElement>;
  tabIndex?: number;
}) {
  return (
    <p
      ref={ref}
      tabIndex={tabIndex}
      role="alert"
      className="rounded-control bg-open-soft px-4 py-3 text-[15px] text-open outline-none"
    >
      {sentenceOf(error)}
    </p>
  );
}
