// The password link an operator passes on (S14): shown once, never fetched again.
import { useState } from "react";
import type { PasswordLinkOut } from "../../api/schema";
import { LIMITS } from "../../api/vocabulary";
import { PRIMARY, SECONDARY } from "../../layout/buttons";

const sentOn = ({ mailed, person }: PasswordLinkOut): string => {
  if (mailed === true) return `It was mailed to ${person.email} too.`;
  if (mailed === false) return "Mailing it failed, so pass it on yourself.";
  return "This site sends no mail, so pass it on yourself.";
};

export function PasswordLink({ made, onDone }: { made: PasswordLinkOut; onDone: () => void }) {
  const [copied, setCopied] = useState(false);
  const copy = async (field: HTMLInputElement | null) => {
    field?.select(); // where a page may not write the clipboard, it is ready to copy by hand
    try {
      await navigator.clipboard.writeText(made.link);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };
  return (
    <section
      aria-label="Password link"
      className="flex flex-col gap-2.5 rounded-panel border border-border bg-surface px-5 py-[18px]"
    >
      <h2 className="text-[14.5px] font-semibold">
        A password link for {made.person.name || made.person.email}
      </h2>
      <form
        className="grid items-center gap-3 sm:grid-cols-[minmax(0,1fr)_auto_auto]"
        onSubmit={(event) => {
          event.preventDefault();
          void copy(event.currentTarget.querySelector("input"));
        }}
      >
        <input
          readOnly
          aria-label="The link"
          value={made.link}
          onFocus={(event) => event.target.select()}
          className="h-10 rounded-control border border-border-2 bg-surface px-3 font-mono text-[13px] outline-none focus:border-sel"
        />
        <button type="submit" className={PRIMARY}>
          {copied ? "Copied" : "Copy"}
        </button>
        <button type="button" className={SECONDARY} onClick={onDone}>
          Done
        </button>
      </form>
      <p role="status" className="text-[12.5px] text-ink-3">
        Shown only now. It works once, for {LIMITS.linkDays} days. {sentOn(made)}
      </p>
    </section>
  );
}
