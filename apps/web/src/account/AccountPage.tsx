// L17 · Account (M8.1, the Account board): who you are, your data, and deleting the account.
// Deleting needs the password again (allauth's reauthentication) and anonymises the account.

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type ReactNode, useState } from "react";
import { Navigate } from "react-router";
import { deleteAccount, EXPORT_URL, renameAccount } from "../api/account";
import { ROLE_LABEL } from "../api/accounts";
import { continueWith, reauthenticate } from "../api/auth";
import { queryKeys, useAccount, useAuthChange, useMe } from "../api/queries";
import { refusalOf } from "../api/refusal";
import type { Role } from "../api/schema";
import { withNext } from "../common/next";
import { PRIMARY, SECONDARY } from "../layout/buttons";
import { ErrorNotice } from "../layout/ErrorNotice";
import { leave } from "../layout/leave";
import { TopBar } from "../layout/TopBar";
import { usePageTitle } from "../layout/title";
import { forgetAccount } from "../learner/useEvidence";
import { FormField } from "../ui/FormField";

const METHODS: Record<string, string> = { password: "Password", github: "GitHub" };
const DANGER =
  "self-start rounded-[9px] border border-open bg-surface px-[13px] py-[7px] text-[13px] font-semibold text-open disabled:opacity-60";

function Section({ title, lead, children }: { title: string; lead?: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-2 rounded-panel border border-border bg-surface px-6 py-5">
      <div className="flex flex-col gap-0.5 pb-1.5">
        <h2 className="text-[15.5px] font-semibold">{title}</h2>
        {lead !== undefined && <p className="text-[13px] text-ink-2">{lead}</p>}
      </div>
      {children}
    </section>
  );
}

function Row({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="grid grid-cols-[96px_minmax(0,1fr)_auto] sm:grid-cols-[180px_minmax(0,1fr)_auto] items-center gap-4 border-t border-border py-3 text-[14px]">
      <span className="text-ink-2">{name}</span>
      {children}
    </div>
  );
}

export function AccountPage() {
  usePageTitle("Account");
  const me = useMe();
  if (me.isPending) return null;
  if (me.data?.user == null) return <Navigate to={withNext("/sign-in", "/account")} replace />;
  return (
    <>
      <TopBar />
      <main className="mx-auto flex w-full max-w-[720px] flex-col gap-[18px] px-4 py-8">
        <h1 className="text-[32px] font-semibold tracking-[-0.02em]">Account</h1>
        <Details />
      </main>
    </>
  );
}

function Details() {
  const account = useAccount();
  const client = useQueryClient();
  const changed = useAuthChange();
  const [editing, setEditing] = useState<string | null>(null);
  const rename = useMutation({
    mutationFn: (name: string) => renameAccount(name),
    onSuccess: async (saved) => {
      client.setQueryData(queryKeys.account, saved);
      setEditing(null);
      await changed();
    },
  });
  if (account.isPending) return <p className="text-ink-2">Loading your account…</p>;
  if (account.isError) return <ErrorNotice error={account.error} />;
  const { name, email, role, created_at, methods, last_link } = account.data;
  return (
    <>
      <Section title="Your account">
        <Row name="Name">
          {editing === null ? (
            <>
              <span>{name || "—"}</span>
              <button type="button" className={SECONDARY} onClick={() => setEditing(name)}>
                Edit
              </button>
            </>
          ) : (
            <form
              className="col-span-2 flex items-end gap-3"
              onSubmit={(event) => {
                event.preventDefault();
                rename.mutate(editing);
              }}
            >
              <div className="flex-1">
                <FormField label="Name" value={editing} onChange={setEditing} autoComplete="name" />
              </div>
              <button type="submit" className={PRIMARY} disabled={rename.isPending}>
                Save
              </button>
            </form>
          )}
        </Row>
        <Row name="Email">
          <span>{email}</span>
        </Row>
        <Row name="Role">
          <span>{role === "" ? "Learner" : (ROLE_LABEL[role as Role] ?? role)}</span>
        </Row>
        <Row name="Signs in with">
          <span>{methods.map((method) => METHODS[method] ?? method).join(" · ")}</span>
        </Row>
        <Row name="Since">
          <span>{new Date(created_at).toLocaleDateString()}</span>
        </Row>
        {last_link !== null && (
          <Row name="Last password link">
            <span>
              Made by {last_link.by} on {new Date(last_link.at).toLocaleDateString()}
            </span>
          </Row>
        )}
        {rename.error !== null && <ErrorNotice error={rename.error} />}
      </Section>
      <Section
        title="Your data"
        lead="Everything Code keeps for you: your account, your routes and what you’ve answered."
      >
        <a href={EXPORT_URL} download className={`${SECONDARY} self-start`}>
          Download my data
        </a>
        <p className="text-[12.5px] text-ink-3">
          A JSON file. Nobody on the team sees an individual learner’s record.
        </p>
      </Section>
      <DeleteSection usesPassword={methods.includes("password")} />
    </>
  );
}

/** The API asks for a recent sign-in (CA0113): a GitHub account gets one through GitHub. */
const needsSignIn = (error: Error | null) => refusalOf(error)?.code === "CA0113";

function DeleteSection({ usesPassword }: { usesPassword: boolean }) {
  const me = useMe();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const remove = useMutation({
    mutationFn: async () => {
      if (usesPassword) await reauthenticate(password);
      await deleteAccount();
      // Its evidence goes from this browser too (M8.2 D5).
      const owner = me.data?.user?.public_id;
      if (owner) await forgetAccount(owner);
    },
    // A full load of Start: nothing the deleted account's session asked stays in memory.
    onSuccess: () => leave("/"),
  });
  return (
    <Section
      title="Delete account"
      lead="Removes your account and everything Code keeps for you. It can’t be undone."
    >
      {open ? (
        <form
          className="flex flex-col gap-3"
          onSubmit={(event) => {
            event.preventDefault();
            remove.mutate();
          }}
        >
          {usesPassword && (
            <FormField
              label="Password"
              type="password"
              value={password}
              onChange={setPassword}
              autoComplete="current-password"
            />
          )}
          {remove.error !== null && <ErrorNotice error={remove.error} />}
          {!usesPassword && needsSignIn(remove.error) && (
            <button
              type="button"
              className={SECONDARY}
              onClick={() => continueWith("github", "/account")}
            >
              Sign in with GitHub again
            </button>
          )}
          <button type="submit" className={DANGER} disabled={remove.isPending}>
            Delete my account
          </button>
        </form>
      ) : (
        <>
          <button type="button" className={DANGER} onClick={() => setOpen(true)}>
            Delete account…
          </button>
          <p className="text-[12.5px] text-ink-3">
            {usesPassword
              ? "You’ll confirm with your password."
              : "You’ll confirm here; you signed in with GitHub."}
          </p>
        </>
      )}
    </Section>
  );
}
