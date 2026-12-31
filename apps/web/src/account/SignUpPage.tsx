// L16 · Sign up (M8.1, the SignUp board): anyone 13 or older, with GitHub or email; an email
// account enters the mailed code. Closed, an operator adds people (part 5, A4). Everything in Code works without an account.

import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { confirmAge, FormRefused, signUp } from "../api/auth";
import { useAuthChange, useMe } from "../api/queries";
import { LIMITS } from "../api/vocabulary";
import { safeNext, withNext } from "../common/next";
import { PRIMARY, SECONDARY } from "../layout/buttons";
import { ErrorNotice } from "../layout/ErrorNotice";
import { usePageTitle } from "../layout/title";
import { FormField } from "../ui/FormField";
import { AuthCard, AuthPage, FormErrors } from "./AuthCard";
import { ProviderButtons } from "./ProviderButtons";
import { VerifyEmail } from "./VerifyEmail";

const AGE_REFUSED = "sign-up-age-refused";

export function SignUpPage() {
  usePageTitle("Create an account");
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const navigate = useNavigate();
  const changed = useAuthChange();
  const me = useMe();
  const [old, setOld] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const finish = async () => {
    await changed();
    navigate(next);
  };
  const submit = useMutation({
    mutationFn: () => signUp(email, password, old),
    onSuccess: async (step) => {
      if (step === "done") await finish();
    },
  });
  const refused = submit.error instanceof FormRefused ? submit.error.byField : {};

  if (submit.data === "verify") {
    return (
      <AuthPage>
        <VerifyEmail email={email} onDone={finish} next={next} />
      </AuthPage>
    );
  }
  if (me.isPending) return <AuthPage>{null}</AuthPage>;
  if (me.data?.site.sign_up === false) {
    return (
      <AuthPage>
        <AuthCard
          title="Ask for an account"
          lead="Whoever runs this site adds its people. Everything works without an account."
        >
          <Link to={withNext("/sign-in", next)} className={`${SECONDARY} self-start`}>
            Sign in
          </Link>
        </AuthCard>
      </AuthPage>
    );
  }
  return (
    <AuthPage>
      <AuthCard
        title="Create an account"
        lead="to keep what you know and your routes on any device. Everything works without one."
      >
        <label className="flex items-start gap-2.5 text-[13.5px] leading-normal">
          <input
            type="checkbox"
            checked={old}
            onChange={(event) => setOld(event.target.checked)}
            aria-invalid={refused.thirteen_or_older !== undefined}
            aria-describedby={refused.thirteen_or_older ? AGE_REFUSED : undefined}
            className="mt-0.5 size-[18px] accent-btn"
          />
          I’m 13 or older
        </label>
        <FormErrors id={AGE_REFUSED} errors={refused.thirteen_or_older} />
        <ProviderButtons next={next} rule="after" disabled={!old} prepare={confirmAge} />
        <form
          className="flex flex-col gap-[18px]"
          onSubmit={(event) => {
            event.preventDefault();
            submit.mutate();
          }}
        >
          <FormField
            label="Email"
            type="email"
            value={email}
            onChange={setEmail}
            errors={refused.email}
            autoComplete="email"
          />
          <FormField
            label="Password"
            type="password"
            value={password}
            onChange={setPassword}
            hint={`At least ${LIMITS.password} characters.`}
            errors={refused.password}
            autoComplete="new-password"
          />
          <FormErrors errors={refused[""]} refused={refused} />
          {submit.error !== null && !(submit.error instanceof FormRefused) && (
            <ErrorNotice error={submit.error} />
          )}
          <button type="submit" className={PRIMARY} disabled={submit.isPending}>
            Create account
          </button>
        </form>
        <p className="text-center text-[13.5px] text-ink-2">
          Have an account?{" "}
          <Link to={withNext("/sign-in", next)} className="text-sel">
            Sign in
          </Link>
        </p>
      </AuthCard>
    </AuthPage>
  );
}
