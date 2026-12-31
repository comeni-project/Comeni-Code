// The account menu of the AccountMenu board, trimmed to what exists (M4S.1): who you are, your
// Account (M8.1), What you know (M8.8), Open Studio for the team, Sign out.
import { useMutation } from "@tanstack/react-query";
import { Link } from "react-router";
import { useAuthoring, useNotices } from "../api/queries";
import type { MemberOut } from "../api/schema";
import { signOutAfterSending } from "../learner/useEvidence";
import { homeFor } from "../studio/pages";
import { leave } from "./leave";

const ITEM = "flex rounded-[8px] px-3.5 py-2.5 text-left text-[14px] hover:bg-bg";

export function AccountMenu({ user, onClose }: { user: MemberOut; onClose: () => void }) {
  const hasStudio = homeFor(user.role, useAuthoring()) !== undefined;
  const waiting = useNotices().data?.length ?? 0;
  const out = useMutation({
    mutationFn: () => signOutAfterSending(user.public_id),
    // A full load of Start: nothing the signed-in session asked stays in memory, and a Studio
    // page's gate never sees the sign-out and sends you to Sign in instead.
    onSuccess: () => leave("/"),
  });
  return (
    <div
      role="menu"
      className="absolute top-full right-0 z-10 mt-2 flex w-72 flex-col rounded-panel border border-border bg-surface p-2 shadow-[var(--float)]"
    >
      <div className="flex flex-col gap-0.5 border-b border-border px-3.5 pt-2.5 pb-3">
        <span className="text-[14px] font-semibold">{user.name || user.email}</span>
        {user.name !== "" && <span className="text-[12.5px] text-ink-3">{user.email}</span>}
      </div>
      <Link role="menuitem" to="/knowledge" onClick={onClose} className={ITEM}>
        What you know
      </Link>
      <Link role="menuitem" to="/account" onClick={onClose} className={ITEM}>
        Account
      </Link>
      {hasStudio && (
        <Link role="menuitem" to="/studio" onClick={onClose} className={ITEM}>
          Open Studio
          {waiting > 0 && (
            <span className="ml-auto rounded-pill bg-open-soft px-2 text-[12px] font-medium text-open">
              {waiting} {waiting === 1 ? "needs" : "need"} you
            </span>
          )}
        </Link>
      )}
      <Link role="menuitem" to="/privacy" onClick={onClose} className={ITEM}>
        Privacy
      </Link>
      {/* A file beside the app, made when it is built (self-hosting part 6, L8). */}
      <a role="menuitem" href="/licenses.txt" target="_blank" rel="noopener" className={ITEM}>
        Licences
      </a>
      <button role="menuitem" type="button" onClick={() => out.mutate()} className={ITEM}>
        Sign out
      </button>
    </div>
  );
}
