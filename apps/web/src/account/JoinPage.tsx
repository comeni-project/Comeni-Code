// L15 · Join (M8.1, the Join board): an invite grants its role to the account signed in with its
// address. Signed in with it: Accept. With another: sign out. Signed out: sign in or sign up,
// and back here. Without an invite, /join is sign-up.

import { useMutation } from "@tanstack/react-query";
import { Link, Navigate, useNavigate, useParams } from "react-router";
import { acceptInvite, ROLE_LABEL } from "../api/accounts";
import { useAuthChange, useInvite, useMe } from "../api/queries";
import type { Role } from "../api/schema";
import { withNext } from "../common/next";
import { PRIMARY, SECONDARY } from "../layout/buttons";
import { ErrorNotice } from "../layout/ErrorNotice";
import { usePageTitle } from "../layout/title";
import { signOutAfterSending } from "../learner/useEvidence";
import { AuthCard, AuthPage } from "./AuthCard";

export function JoinPage() {
  usePageTitle("Join");
  const { token } = useParams();
  if (token === undefined) return <Navigate to="/sign-up" replace />;
  return (
    <AuthPage>
      <Invited token={token} />
    </AuthPage>
  );
}

function Invited({ token }: { token: string }) {
  const invite = useInvite(token);
  const me = useMe();
  const navigate = useNavigate();
  const changed = useAuthChange();
  const accept = useMutation({
    mutationFn: () => acceptInvite(token),
    onSuccess: async () => {
      await changed();
      navigate("/studio");
    },
  });
  const out = useMutation({
    mutationFn: () => signOutAfterSending(me.data?.user?.public_id ?? null),
    onSuccess: changed,
  });

  if (invite.isPending || me.isPending) {
    return <p className="text-[15px] text-ink-2">Loading the invite…</p>;
  }
  if (invite.isError) {
    return (
      <AuthCard title="This invite can’t be used">
        <ErrorNotice error={invite.error} />
      </AuthCard>
    );
  }
  const { email, role } = invite.data;
  const label = (ROLE_LABEL[role as Role] ?? role).toLowerCase();
  const user = me.data?.user ?? null;
  const back = `/join/${token}`;
  let action = (
    <>
      <p className="text-[14px] leading-relaxed text-ink-2">
        Sign in with that address, or create an account with it. You’ll come back here to accept.
      </p>
      <Link to={withNext("/sign-in", back)} className={PRIMARY}>
        Sign in
      </Link>
      <Link to={withNext("/sign-up", back)} className={`${SECONDARY} justify-center`}>
        Create an account
      </Link>
    </>
  );
  if (user !== null && user.email.toLowerCase() === email.toLowerCase()) {
    action = (
      <>
        <p className="text-[14px] leading-relaxed text-ink-2">
          You’re signed in as {user.email}. Accepting adds the {label} role to this account; what
          you know stays as it is.
        </p>
        {accept.error !== null && <ErrorNotice error={accept.error} />}
        <button
          type="button"
          className={PRIMARY}
          disabled={accept.isPending}
          onClick={() => accept.mutate()}
        >
          Accept
        </button>
      </>
    );
  } else if (user !== null) {
    action = (
      <>
        <p className="text-[14px] leading-relaxed text-ink-2">
          You’re signed in as <b className="font-semibold text-ink">{user.email}</b>. This invite is
          for another address: sign out, then sign in or create an account with {email}.
        </p>
        <button
          type="button"
          className={`${SECONDARY} self-start`}
          disabled={out.isPending}
          onClick={() => out.mutate()}
        >
          Sign out
        </button>
      </>
    );
  }
  return (
    <AuthCard
      title="Join the Studio team"
      tag={
        <span className="self-start rounded-pill bg-sel-soft px-2.5 py-0.5 text-[11.5px] font-semibold text-sel">
          Invite · {label}
        </span>
      }
      lead={
        <>
          This invite is for <b className="font-semibold text-ink">{email}</b>, to write for Comeni
          Code’s Studio as {/^[aeiou]/.test(label) ? "an" : "a"} {label}. It works once.
        </>
      }
    >
      {action}
    </AuthCard>
  );
}
