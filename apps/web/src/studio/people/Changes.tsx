// Who changed whose access, and when (S14): one person's, or the whole site's.
import { useAccessChanges } from "../../api/queries";
import type { AccessChangeOut } from "../../api/schema";
import { SECONDARY } from "../../layout/buttons";
import { ErrorNotice } from "../../layout/ErrorNotice";
import { heldName } from "./RoleSwitch";

const role = (value: string) => heldName(value).toLowerCase();

/** What happened, as a sentence's end: "Op · changed Ada from author to reviewer". */
export function said(change: AccessChangeOut): string {
  const { who } = change;
  const says: Record<AccessChangeOut["kind"], string> = {
    added: `added ${who} as ${role(change.role_to)}`,
    link: `made ${who} a password link`,
    role: `changed ${who} from ${role(change.role_from)} to ${role(change.role_to)}`,
    deactivated: `deactivated ${who}`,
    reactivated: `reactivated ${who}`,
    removed: `removed ${who} (${role(change.role_from)})`,
  };
  return `${change.by ?? "The command line"} ${says[change.kind]}`;
}

export function Changes({ account }: { account: string | null }) {
  const asked = useAccessChanges(account);
  if (asked.isPending) return <p className="text-ink-2">Loading the changes…</p>;
  if (asked.isError) return <ErrorNotice error={asked.error} />;
  const changes = asked.data.pages.flatMap((page) => page.changes);
  if (changes.length === 0) return <p className="text-ink-2">Nothing has changed yet.</p>;
  return (
    <div className="flex flex-col items-start gap-3">
      <ul className="w-full rounded-panel border border-border bg-surface">
        {changes.map((change) => (
          <li
            key={change.id}
            className="flex flex-wrap justify-between gap-x-6 gap-y-1 border-b border-border px-[18px] py-3 text-[13.5px] last:border-0"
          >
            <span>{said(change)}</span>
            <time dateTime={change.at} className="text-ink-3">
              {new Date(change.at).toLocaleString(undefined, {
                dateStyle: "medium",
                timeStyle: "short",
              })}
            </time>
          </li>
        ))}
      </ul>
      {asked.hasNextPage && (
        <button
          type="button"
          className={SECONDARY}
          disabled={asked.isFetchingNextPage}
          onClick={() => asked.fetchNextPage()}
        >
          Show older
        </button>
      )}
    </div>
  );
}
