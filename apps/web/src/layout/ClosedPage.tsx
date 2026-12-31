// L19 · Being restored (self-hosting part 8, B8): instead of the whole app, on a page loaded while
// the site is closed, so no answer is written that nobody can sign in to keep. It opens by itself.
import { usePageTitle } from "./title";

export function ClosedPage() {
  usePageTitle("Back soon");
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center gap-2 px-7">
      <h1 className="text-[30px] font-semibold tracking-[-0.02em]">Back soon</h1>
      <p className="text-[15px] leading-[1.65] text-ink-2">
        This site is being restored from a backup. This page opens by itself when it is ready.
      </p>
    </main>
  );
}
