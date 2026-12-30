// L14 · Sign in (M4.8a spec, M4S.1–M4S.2): providers first, then email and password.
import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { FormRefused, signIn } from "../api/auth";
import { useAuthChange, useSite } from "../api/queries";
import { safeNext, withNext } from "../common/next";
import { PRIMARY } from "../layout/buttons";
import { ErrorNotice } from "../layout/ErrorNotice";
import { usePageTitle } from "../layout/title";
import { FormField } from "../ui/FormField";
import { AuthCard, AuthPage, FormErrors } from "./AuthCard";
import { ProviderButtons } from "./ProviderButtons";
import { VerifyEmail } from "./VerifyEmail";

export function SignInPage() {
  usePageTitle("Sign in");
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const navigate = useNavigate();
  const changed = useAuthChange();
  const signUp = useSite()?.sign_up === true;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const finish = async () => {
    await changed();
    navigate(next);
  };
  const submit = useMutation({
    mutationFn: () => signIn(email, password),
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
  return (
    <AuthPage>
      <AuthCard
        title="Sign in"
        lead="to keep your routes and what you know, and to open Studio if you’re on the team."
      >
        <ProviderButtons next={next} rule="after" />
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
            errors={refused.password}
            autoComplete="current-password"
          />
          <Link to="/reset-password" className="-mt-2 self-end text-[13px] text-sel">
            Forgot your password?
          </Link>
          <FormErrors errors={refused[""]} refused={refused} />
          {submit.error !== null && !(submit.error instanceof FormRefused) && (
            <ErrorNotice error={submit.error} />
          )}
          <button type="submit" className={PRIMARY} disabled={submit.isPending}>
            Sign in
          </button>
        </form>
        {signUp && (
          <p className="text-center text-[13.5px] text-ink-2">
            New here?{" "}
            <Link to={withNext("/sign-up", next)} className="text-sel">
              Create an account
            </Link>
          </p>
        )}
      </AuthCard>
    </AuthPage>
  );
}
