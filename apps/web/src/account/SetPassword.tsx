// L15 · Setting a password (self-hosting part 5, A2, A3): the one link, mailed or passed on by an
// operator, and asking for one by mail where the site sends any. allauth mails nobody for an unknown
// address, so the page says the same whoever asked.
import { useMutation } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import { FormRefused, requestPasswordReset, resetPassword } from "../api/auth";
import { useMe, usePasswordLink, useSite } from "../api/queries";
import { LIMITS } from "../api/vocabulary";
import { PRIMARY, SECONDARY } from "../layout/buttons";
import { ErrorNotice } from "../layout/ErrorNotice";
import { usePageTitle } from "../layout/title";
import { FormField } from "../ui/FormField";
import { AuthCard, AuthPage, FormErrors } from "./AuthCard";

export function ForgotPasswordPage() {
  usePageTitle("Forgot your password?");
  const me = useMe();
  if (me.isPending) return <AuthPage>{null}</AuthPage>;
  return (
    <AuthPage>
      {me.data?.site.mail === false ? (
        <AuthCard
          title="Forgot your password?"
          lead="Ask whoever runs this site for a new password link."
        />
      ) : (
        <AskByMail />
      )}
    </AuthPage>
  );
}

function AskByMail() {
  const [email, setEmail] = useState("");
  const send = useMutation({ mutationFn: () => requestPasswordReset(email) });
  const refused = send.error instanceof FormRefused ? send.error.byField : {};
  return (
    <AuthCard title="Forgot your password?" lead="We’ll mail a link to set a new one.">
      {send.isSuccess ? (
        <p className="text-[14px] text-ink-2">
          If an account has that address, a link is on its way.
        </p>
      ) : (
        <form
          className="flex flex-col gap-[18px]"
          onSubmit={(event) => {
            event.preventDefault();
            send.mutate();
          }}
        >
          <FormField
            label="Email"
            type="email"
            value={email}
            onChange={setEmail}
            errors={refused.email}
          />
          <FormErrors errors={refused[""]} refused={refused} />
          {send.error !== null && !(send.error instanceof FormRefused) && (
            <ErrorNotice error={send.error} />
          )}
          <button type="submit" className={PRIMARY} disabled={send.isPending}>
            Send a link
          </button>
        </form>
      )}
    </AuthCard>
  );
}

/** The link's secret, taken out of the address bar once read: it is after the `#`, which no browser
 * sends, and should not stay in the history of a shared computer either. */
function useSecret(): string {
  const { hash, pathname } = useLocation();
  const navigate = useNavigate();
  const [secret, setSecret] = useState(hash.slice(1));
  useEffect(() => {
    if (hash === "") return;
    setSecret(hash.slice(1)); // a second link opened in the same tab
    navigate(pathname, { replace: true });
  }, [hash, pathname, navigate]);
  return secret;
}

export function SetPasswordPage() {
  usePageTitle("Set your password");
  const secret = useSecret();
  return (
    <AuthPage>
      <Setting key={secret} secret={secret} />
    </AuthPage>
  );
}

function Setting({ secret }: { secret: string }) {
  const held = usePasswordLink(secret);
  const [password, setPassword] = useState("");
  const set = useMutation({ mutationFn: () => resetPassword(secret, password) });
  const refused = set.error instanceof FormRefused ? set.error.byField : {};
  if (set.isSuccess) {
    return (
      <AuthCard title="Your password is set">
        <Link to="/sign-in" className={`${SECONDARY} self-start`}>
          Sign in
        </Link>
      </AuthCard>
    );
  }
  if (secret === "" || held.data === null || refused.key !== undefined) return <NoLonger />;
  if (held.isPending) return <p className="text-[15px] text-ink-2">Checking the link…</p>;
  // Only when it was never read: a later check that fails must not take the form away.
  if (held.data === undefined) return <ErrorNotice error={held.error} />;
  return (
    <AuthCard
      title="Set your password"
      lead={
        <>
          for <b className="font-semibold text-ink">{held.data}</b>.
        </>
      }
    >
      <form
        className="flex flex-col gap-[18px]"
        onSubmit={(event) => {
          event.preventDefault();
          set.mutate();
        }}
      >
        <FormField
          label="New password"
          type="password"
          value={password}
          onChange={setPassword}
          hint={`At least ${LIMITS.password} characters.`}
          errors={refused.password}
          autoComplete="new-password"
        />
        <FormErrors errors={refused[""]} refused={refused} />
        {set.error !== null && !(set.error instanceof FormRefused) && (
          <ErrorNotice error={set.error} />
        )}
        <button type="submit" className={PRIMARY} disabled={set.isPending}>
          Set the password
        </button>
      </form>
    </AuthCard>
  );
}

function NoLonger() {
  const mail = useSite()?.mail === true;
  return (
    <AuthCard
      title="This link no longer works"
      lead={`A link works once, for ${LIMITS.linkDays} days, and a newer one replaces it. ${
        mail ? "Ask for a new one." : "Ask whoever runs this site for a new one."
      }`}
    >
      {mail && (
        <Link to="/reset-password" className={`${SECONDARY} self-start`}>
          Send a new link
        </Link>
      )}
    </AuthCard>
  );
}
