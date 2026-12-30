// S14 · Team (M4.8a spec, M4S.5): invite, the members, and the pending invites. Operators only;
// the shell's gate and the API's studio(OPERATOR) both say so.
import { useAuthoring, useMe } from "../../api/queries";
import { InviteForm } from "./InviteForm";
import { InvitesPanel } from "./InvitesPanel";
import { MembersPanel } from "./MembersPanel";

export function TeamPage() {
  const authoring = useAuthoring();
  const you = useMe().data?.user?.public_id;
  return (
    <>
      <header className="flex flex-col gap-1">
        <h1 className="text-[26px] font-semibold tracking-[-0.02em]">Team</h1>
        <p className="text-[13.5px] text-ink-2">
          {authoring
            ? "Who writes, reviews and lands content."
            : "Who looks after this site's tracks, AI and people."}{" "}
          Only operators see this page.
        </p>
      </header>
      <InviteForm />
      <MembersPanel you={you} />
      <InvitesPanel />
    </>
  );
}
